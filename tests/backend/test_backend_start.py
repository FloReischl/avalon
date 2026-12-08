from types import SimpleNamespace
from unittest.mock import Mock

from avalon.backend import start


def test_backend_start_uses_hosting_configuration(monkeypatch):
    monkeypatch.setattr(
        start, "load_user_config", lambda: SimpleNamespace(hosting=SimpleNamespace(host="192.168.1.25", port=9123))
    )
    run = Mock()
    monkeypatch.setattr(start.uvicorn, "run", run)

    start.main()

    run.assert_called_once_with("avalon.backend.main:app", host="192.168.1.25", port=9123, reload=True)
