"""Bounded per-question sessions. No question text or evidence in trace logs."""
import asyncio
import hashlib
import json
import logging
import secrets
import sqlite3
from dataclasses import dataclass, field
from time import monotonic

from fastapi import APIRouter, HTTPException
from pydantic import Field, ValidationError

from . import tools

LIMIT = 5
TIMEOUT = 20
LOG = logging.getLogger("uvicorn.error")


class Start(tools.Args):
    document_id: str = Field(pattern="^[a-f0-9]{32}$")


class Step(Start):
    session: str = Field(min_length=1,max_length=128)
    name: str
    args: dict


@dataclass
class Session:
    doc: str
    expires: float
    count: int = 0
    seen: set = field(default_factory=set)


def router(get_path):
    api = APIRouter(prefix="/agent")
    sessions = {}

    @api.post("/start")
    async def start(body: Start):
        total = tools.page_count(get_path(),body.document_id)
        if not total:
            raise HTTPException(404,"Book unavailable.")
        now = monotonic()
        for key in list(sessions):
            if sessions[key].expires <= now:
                del sessions[key]
        if len(sessions) >= 256:
            del sessions[next(iter(sessions))]
        sid = secrets.token_urlsafe(24)
        sessions[sid] = Session(body.document_id,now+900)
        return dict(session=sid,pages=total,limit=LIMIT,declarations=tools.declarations())

    @api.post("/step",response_model=tools.Result)
    async def step(body: Step):
        run = sessions.get(body.session)
        if not run or run.expires <= monotonic() or run.doc != body.document_id:
            raise HTTPException(403,"Session expired or wrong book.")
        path = get_path()
        if not tools.page_count(path,run.doc):
            raise HTTPException(404,"Book unavailable.")
        begin = monotonic()
        name = body.name if body.name in tools.TOOLS else "unknown"

        def finish(outcome):
            result = outcome if isinstance(outcome,tools.Result) else tools.Result(name=name,outcome=outcome)
            result.duration_ms = round((monotonic()-begin)*1000,2)
            LOG.info(json.dumps(result.model_dump(exclude={"passages"})))
            return result

        if run.count >= LIMIT:
            return finish("limit")
        run.count += 1
        if name == "unknown":
            return finish("unknown_tool")
        try:
            args = tools.TOOLS[name][0].model_validate(body.args)
        except ValidationError:
            return finish("invalid_arguments")
        key = hashlib.sha256((name+args.model_dump_json()).encode()).digest()
        if key in run.seen:
            return finish("duplicate")
        run.seen.add(key)
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(tools.execute,path,run.doc,name,args),timeout=TIMEOUT)
        except asyncio.TimeoutError:
            return finish("timeout")
        except (RuntimeError,LookupError,ValueError,OSError,sqlite3.Error):
            return finish("unavailable")
        if not tools.page_count(path,run.doc):
            raise HTTPException(404,"Book unavailable.")
        return finish(result)

    return api
