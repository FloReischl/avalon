"""Typed Avalon MCP namespaces."""

from avalon.client.http import AvalonHttpClient
from .content import ContentClient
from .file import FileClient
from .mail import MailClient
from .memories import MemoriesClient
from .music import MusicClient
from .news import NewsClient
from .tavily import TavilyClient
from .web import WebClient
from .workflow import WorkflowClient

from avalon.shared.mail_models import (
    MailMessage,
    MailSender,
    MailAttachment,
    MailAttachmentContent,
    MailAttachmentResponse,
    Mail,
    MailProviderStats,
    BatchCategoryItem,
)

class AvalonMcpClient:
    """Namespace for Avalon's typed MCP tools."""

    def __init__(self, http: AvalonHttpClient) -> None:
        self._http = http
        self.content = ContentClient(http)
        self.file = FileClient(http)
        self.mail = MailClient(http)
        self.memories = MemoriesClient(http)
        self.music = MusicClient(http)
        self.news = NewsClient(http)
        self.tavily = TavilyClient(http)
        self.web = WebClient(http)
        self.workflow = WorkflowClient(http)
