import logging
import time

from backend.services import agent, tools
from .test_upload import book, upload, client


def session(client):
    doc = upload(client, book("Roots absorb water.", "Leaves exchange gases.", "")).json()["document_id"]
    start = client.post("/agent/start",json={"document_id":doc}).json()
    assert start["pages"] == 3 and start["limit"] == 5
    assert {x["name"] for x in start["declarations"]} == set(tools.TOOLS)
    assert all("document_id" not in x["parametersJsonSchema"]["properties"] for x in start["declarations"])
    def step(name, args, override=None):
        return client.post("/agent/step",json=dict(session=start["session"],document_id=override or doc,
                                                    name=name,args=args))
    return doc,step


def test_compare_and_trace(client, caplog):
    caplog.set_level(logging.INFO,logger="uvicorn.error")
    doc,step = session(client)
    result = step("compare_sections",dict(first_page=1,second_page=2)).json()
    assert [p["page_number"] for p in result["passages"]] == [1,2]
    assert all(p["document_id"]==doc for p in result["passages"])
    assert "compare_sections" in caplog.text
    assert "Roots" not in caplog.text and doc not in caplog.text
    assert step("compare_sections",dict(second_page=2,first_page=1)).json()["outcome"]=="duplicate"
    assert step("compare_sections",dict(second_page=1,first_page=1)).json()["outcome"]=="invalid_arguments"
    assert step("retrieve_page",dict(page=3)).json()["outcome"]=="empty"
    assert step("retrieve_page",dict(page=4)).json()["outcome"]=="out_of_bounds"
    assert step("retrieve_page",dict(page=1)).json()["outcome"]=="limit"


def test_rejects_injected_arguments_without_logging_them(client,caplog):
    caplog.set_level(logging.INFO,logger="uvicorn.error")
    doc,step=session(client)
    marker="SYNTHETIC_PRIVATE_BODY"
    assert step(marker,{}).json()["outcome"]=="unknown_tool"
    assert step("retrieve_page",dict(page=1,override=marker)).json()["outcome"]=="invalid_arguments"
    assert marker not in caplog.text
    assert step("retrieve_page",dict(page=1)).json()["passages"][0]["document_id"]==doc


def test_session_isolation(client):
    doc,step = session(client)
    other = upload(client,book("Different book")).json()["document_id"]
    assert step("retrieve_page",dict(page=1),other).status_code==403
    for args in (dict(page=1,document_id=other),dict(page=-1),dict(page=True),dict(page="1")):
        assert step("retrieve_page",args).json()["outcome"]=="invalid_arguments"
    assert step("not_a_tool",{}).json()["outcome"]=="unknown_tool"
    assert client.delete("/documents/"+doc).status_code==204
    assert step("retrieve_page",dict(page=1)).status_code==404


def test_search_and_timeout(client, monkeypatch):
    doc,step = session(client)
    assert step("search_document",{"question":"unindexed"}).json()["outcome"]=="unavailable"
    assert client.post("/documents/"+doc+"/index",json={}).json()["status"]=="ready"
    result = step("search_document",{"question":"Roots absorb water."}).json()
    assert result["outcome"]=="ok" and result["passages"][0]["page_number"]==1
    assert step("search_document",{"question":" Roots absorb water. "}).json()["outcome"]=="duplicate"
    monkeypatch.setattr(agent,"TIMEOUT",.01)
    monkeypatch.setattr(tools,"execute",lambda *args:time.sleep(.06))
    assert step("retrieve_page",{"page":1}).json()["outcome"]=="timeout"
