import httpx
import pytest
from evaluation import live_study as live


def test_transport(monkeypatch):
    delays = []
    monkeypatch.setattr(live.time,"sleep",delays.append)
    monkeypatch.setattr(live.generate,"next",0)
    results = iter([None,503,200,429,500,500,500])
    def send(request):
        status = next(results)
        if not status:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(status,json={})
    with httpx.Client(transport=httpx.MockTransport(send)) as api:
        log=[]
        body={"generationConfig":{"maxOutputTokens":2048}}
        live.generate(api,"fake",body,log)
        assert [item["status"] for item in log]==["ReadTimeout",503,200]
        assert delays[1::2]==[1,2]
        with pytest.raises(live.StopRun,match="429"):
            live.generate(api,"fake",body,log)
        assert len(log)==4
        with pytest.raises(live.StopRun,match="exhausted"):
            live.generate(api,"fake",body,log)
        assert len(log)==7
        for huge in [dict(body,contents="a"*48001),{"generationConfig":{"maxOutputTokens":4097}}]:
            with pytest.raises(ValueError):
                live.generate(api,"fake",huge,log)
        assert len(log)==7
