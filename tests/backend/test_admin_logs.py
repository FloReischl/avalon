import asyncio
import logging
from unittest.mock import patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from avalon.backend.api.routes.admin import log_events, router
from avalon.backend.config import LogBufferHandler, log_buffer


def add(handler, message):
    handler.handle(logging.LogRecord('test', logging.INFO, '', 0, message, (), None))


def test_log_buffer_sequence_overflow_and_multiline():
    handler = LogBufferHandler()
    handler.setFormatter(logging.Formatter('%(message)s'))
    assert handler.snapshot() == ([], 0)
    for index in range(501):
        add(handler, f'record {index}')
    add(handler, 'first\nsecond')
    records, sequence = handler.snapshot()
    assert sequence == 502 and len(records) == 500
    assert records[0] == (3, 'record 2')
    assert records[-1] == (502, 'first\nsecond')
    assert handler.since(2) == records
    assert handler.since(1) is None


def test_admin_logs_api_returns_snapshot():
    app = FastAPI()
    app.include_router(router, prefix='/api/v1')
    async def check():
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
            with patch.object(log_buffer, 'snapshot', return_value=([(4, 'one\ntwo')], 4)):
                assert (await client.get('/api/v1/admin/logs')).json() == {'records': [{'sequence': 4, 'line': 'one\ntwo'}], 'sequence': 4}
    asyncio.run(check())


def test_stream_replays_then_waits_and_releases_subscriber():
    async def check():
        handler = LogBufferHandler()
        handler.setFormatter(logging.Formatter('%(message)s'))
        add(handler, 'snapshot')
        _, sequence = handler.snapshot()
        add(handler, 'between')
        with patch('avalon.backend.api.routes.admin.log_buffer', handler):
            stream = log_events(sequence)
            assert 'between' in await anext(stream)
            pending = asyncio.create_task(anext(stream))
            await asyncio.sleep(0)
            add(handler, 'live')
            assert 'live' in await asyncio.wait_for(pending, 1)
            await stream.aclose()
            assert not handler.subscribers
            for _ in range(501): add(handler, 'overflow')
            stream = log_events(sequence)
            assert 'event: reset' in await anext(stream)
            await stream.aclose()
            assert not handler.subscribers
    asyncio.run(check())


def test_snapshot_and_stream_require_bearer():
    from fastapi import Depends
    from avalon.backend.main import AgentBearerMiddleware, require_api_agent
    from avalon.backend.mcp.security import bearer_token_for_agent

    app = FastAPI(dependencies=[Depends(require_api_agent)])
    app.include_router(router, prefix='/api/v1')
    app.add_middleware(AgentBearerMiddleware)

    async def check():
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
            headers = {'Authorization': f'Bearer {bearer_token_for_agent(1)}'}
            for path in ['/api/v1/admin/logs', '/api/v1/admin/logs/stream?after=999999999']:
                assert (await client.get(path)).status_code == 401
                response = await client.get(path, headers=headers)
                assert response.status_code == 200
            assert 'event: reset' in response.text
    asyncio.run(check())
