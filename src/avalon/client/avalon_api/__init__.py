"""Typed REST API namespaces."""
from avalon.client.http import AvalonHttpClient
from .admin import AdminClient
from .agents import AgentsClient
from .assets import AssetsClient
from .attachments import AttachmentsClient
from .audio import AudioClient
from .authorization import AuthorizationClient
from .chat import ChatClient
from .chats import ChatsClient
# from .events import EventsClient
from .health import HealthClient
from .llm import LlmClient
from .runtime import RuntimeClient
from .tasks import TasksClient
from .tts import TtsClient
from .ui import UiClient
from .workflow_executions import WorkflowExecutionsClient

class AvalonApiClient:
    def __init__(self, http: AvalonHttpClient) -> None:
        self._http=http
        self.admin=AdminClient(http)
        self.agents=AgentsClient(http)
        self.assets=AssetsClient(http)
        self.attachments=AttachmentsClient(http)
        self.audio=AudioClient(http)
        self.authorization=AuthorizationClient(http)
        self.chat=ChatClient(http)
        self.chats=ChatsClient(http)
        # self.events=EventsClient(http)
        self.health=HealthClient(http)
        self.llm=LlmClient(http)
        self.runtime=RuntimeClient(http)
        self.tasks=TasksClient(http)
        self.tts=TtsClient(http)
        self.ui=UiClient(http)
        self.workflow_executions=WorkflowExecutionsClient(http)

