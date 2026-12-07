from avalon.backend.state import AvalonState
from avalon.backend.services.avatar_events import AvatarEventManager, get_avatar_event_manager


class AvatarCommand:
    """Select the process-local current avatar."""

    key = "avatar set"

    def __init__(
        self,
        state: AvalonState,
        events: AvatarEventManager | None = None,
    ) -> None:
        self._state = state
        self._events = events or get_avatar_event_manager()

    def get_help(self) -> str:
        avatars = "\n".join(f"  {avatar.key}" for avatar in self._state.avatars)
        if not avatars:
            avatars = "  (none)"
        return (
            "/avatar set <avatar>\n\n"
            "Changes the avatar theme.\n\n"
            f"Available avatars:\n{avatars}"
        )

    async def execute(
        self,
        payload: str,
        context=None,
    ) -> str:
        del context

        if not self._state.set_current_avatar(payload):
            return "invalid avatar key"

        self._events.publish()
        return "ok"
