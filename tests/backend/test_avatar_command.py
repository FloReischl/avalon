"""The companion is selected by the active chat, not a command."""
from types import SimpleNamespace

from avalon.backend.commands.factory import build_command_registry
from avalon.backend.commands.parser import parse_command


def test_avatar_command_is_not_registered():
    registry = build_command_registry(SimpleNamespace())
    request = parse_command("/avatar set other")
    assert request is not None
    assert registry.match(request) is None
