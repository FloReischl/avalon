"""Extension point for Avalon's typed MCP clients."""

from avalon_client.http import AvalonHttpClient


class AvalonMcpClient:
    """Namespace for typed MCP clients added by later specifications."""

    def __init__(self, http: AvalonHttpClient) -> None:
        self._http = http
