"""Administrative backend information."""

import json

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.config import log_buffer

router = APIRouter(prefix="/admin", tags=["admin"])


class LogRecord(BaseModel):
    sequence: int
    line: str


class LogSnapshot(BaseModel):
    records: list[LogRecord]
    sequence: int


@router.get("/logs", response_model=LogSnapshot)
async def get_logs() -> LogSnapshot:
    """Return the current backend log snapshot."""
    records, sequence = log_buffer.snapshot()
    return LogSnapshot(records=[LogRecord(sequence=seq, line=line) for seq, line in records], sequence=sequence)


async def log_events(sequence: int):
    event = log_buffer.subscribe()
    try:
        while True:
            event.clear()
            records = log_buffer.since(sequence)
            if records is None:
                yield 'event: reset\ndata: {}\n\n'
                return
            for seq, line in records:
                yield f"event: log\ndata: {json.dumps({'sequence': seq, 'line': line})}\n\n"
                sequence = seq
            await event.wait()
    finally:
        log_buffer.unsubscribe(event)


@router.get('/logs/stream')
async def stream_logs(after: int = Query(ge=0)) -> StreamingResponse:
    return StreamingResponse(log_events(after), media_type='text/event-stream')
