"""Tests for content.create-audio MCP tool and permission."""

from __future__ import annotations

from unittest.mock import Mock

import asyncio
import json
import pytest

from avalon.backend.authorization.permissions import ContentCreateAudioPermission
from avalon.backend.authorization.exceptions import PermissionDenied
from avalon.backend.mcp.server import create_mcp_server
from avalon.backend.mcp.security import current_agent_id
import avalon.backend.mcp.server as mcp_server_module
from avalon.backend.persistence.models import PermissionSet


class FakeAudioCreationService:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    async def create_audio(self, content: str, output_file: str, voice: str) -> None:
        self.calls.append((content, output_file, voice))


def test_content_create_audio_permission_allows_paths_in_scope() -> None:
    permission = ContentCreateAudioPermission()
    pp = PermissionSet(
        scope=json.dumps(["/tmp/avalon/audio"]),
        validity_type="duration",
        default_expiry=7200,
    )

    assert permission.allows(pp, ["/tmp/avalon/audio/lorem.mp3"])
    assert permission.allows(pp, ["/tmp/avalon/audio/sub/test.mp3"])
    assert not permission.allows(pp, ["/etc/passwd"])
    assert not permission.allows(pp, ["/tmp/other/audio.mp3"])


def test_content_create_audio_permission_items_and_formatting() -> None:
    permission = ContentCreateAudioPermission()
    args = {"content": "Lorem ipsum", "output_file": "/tmp/avalon/audio/lorem.mp3", "voice": "default"}

    items = permission.items(args)
    assert items == ["/tmp/avalon/audio/lorem.mp3"]
    assert permission.format(items[0]) == "Audiodatei erzeugen: /tmp/avalon/audio/lorem.mp3"

    approved = permission.approved_arguments(items, args)
    assert approved == args


def test_mcp_server_exposes_content_tool() -> None:
    mcp = create_mcp_server(web_search_service=Mock(), web_content_service=Mock(), audio_creation_service=FakeAudioCreationService())  # type: ignore[arg-type]
    tools = asyncio.run(mcp.list_tools())
    tool_names = [tool.name for tool in tools]
    assert "content.create-audio" in tool_names


@pytest.mark.asyncio
async def test_content_tool_delegates_to_service() -> None:
    service = FakeAudioCreationService()
    mcp = create_mcp_server(web_search_service=Mock(), web_content_service=Mock(), audio_creation_service=service)  # type: ignore[arg-type]

    await mcp.call_tool("content.create-audio", {"content": "Test content", "output_file": "/tmp/avalon/audio/test.mp3", "voice": "annett"})
    assert service.calls == [("Test content", "/tmp/avalon/audio/test.mp3", "annett")]


@pytest.mark.asyncio
async def test_mcp_call_denies_audio_creation_outside_scope(monkeypatch) -> None:
    class FakeEngine:
        def dispose(self):
            pass

    class FakeRepository:
        def __init__(self, _):
            pass

        def get_permission_set_catalog_ids(self, agent_id):
            return {42}

        def get_permission_catalog_id(self, context, key):
            assert (context, key) == ("content", "create-audio")
            return 42

        def get_permission_set_by_catalog_id(self, agent_id, catalog_id):
            return PermissionSet(
                agent_id=agent_id,
                permission_catalog_id=catalog_id,
                scope=json.dumps(["/tmp/allowed"]),
                validity_type="duration",
                default_expiry=7200,
            )

        def get_grants(self, definition_id):
            return []

    monkeypatch.setattr(mcp_server_module, "AuthorizationRepository", FakeRepository)
    monkeypatch.setattr(mcp_server_module, "create_database_engine", FakeEngine)
    monkeypatch.setattr(mcp_server_module, "create_session_factory", lambda _: object())

    token = current_agent_id.set(7)
    try:
        service = FakeAudioCreationService()
        mcp = create_mcp_server(web_search_service=Mock(), web_content_service=Mock(), audio_creation_service=service)
        with pytest.raises(PermissionDenied, match="content/create-audio is not allowed by agent scope"):
            await mcp.call_tool(
                "content.create-audio",
                {"content": "Hello", "output_file": "/tmp/forbidden/audio.mp3"},
            )
        assert service.calls == []
    finally:
        current_agent_id.reset(token)

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--capture=no"])
