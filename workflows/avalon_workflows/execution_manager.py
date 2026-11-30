"""Local persistence setup for debugging registered workflows."""

import asyncio
from datetime import datetime
from io import StringIO
import json
from pathlib import Path

from sqlalchemy import select
import sys
from typing import Any, Callable, Coroutine
import yaml
from avalon_client import AvalonClient

from app.agents_config import load_agents_config
from app.persistence.database import create_database_engine, create_session_factory
from app.persistence.models import Agent, Chat, TechnicalMessage, WorkflowExecution
from app.workflows_config import load_workflows_config


PROJECT_ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS_CONFIG_PATH = PROJECT_ROOT / "data/blueprints/user.flo/workflows.yaml"
AGENTS_CONFIG_PATH = PROJECT_ROOT / "data/blueprints/user.flo/agents.yaml"
BACKEND_URL = "http://127.0.0.1:8095"
DEFAULT_AGENT_ID = 1  # Standard Agent ID in Avalon


class WorkflowExecutionManager:
    """Create persisted workflow executions for local debugging."""

    def __init__(self) -> None:
        self.agents_yaml = Path(Path(__file__).parent, "../../data/blueprints/user.flo/agents.yaml")
        pass

    def create_execution(
        self,
        chat_title: str,
        workflow_key: str,
        agent_name: str,
    ) -> int:
        workflows = load_workflows_config(WORKFLOWS_CONFIG_PATH)
        try:
            workflows.get(workflow_key)
        except KeyError as exc:
            raise KeyError(f"Unknown workflow: {workflow_key}") from exc

        agents = load_agents_config(AGENTS_CONFIG_PATH)
        configured_agent = next(
            (agent for agent in agents.agents if agent.name == agent_name), None
        )
        if configured_agent is None:
            raise KeyError(f"Agent '{agent_name}' not found.")

        engine = create_database_engine()
        factory = create_session_factory(engine)
        try:
            with factory.begin() as session:
                agent = session.scalar(
                    select(Agent).where(Agent.key == configured_agent.key)
                )
                if agent is None:
                    raise LookupError(f"Agent '{agent_name}' is not persisted.")

                chat = session.scalar(
                    select(Chat)
                    .where(Chat.title == chat_title)
                    .order_by(Chat.created_at.desc(), Chat.id.desc())
                )
                if chat is None:
                    raise LookupError(f"Chat '{chat_title}' not found.")
                if chat.agent_id != agent.id:
                    raise ValueError("Chat does not belong to agent.")

                progress_message = TechnicalMessage(
                    chat_id=chat.id,
                    seq=chat.next_message_seq,
                    agent_id=chat.agent_id,
                )
                chat.next_message_seq += 1
                execution = WorkflowExecution(
                    progress_message=progress_message,
                    workflow_key=workflow_key,
                    state="running",
                )
                session.add_all([progress_message, execution])
                session.flush()
                return execution.id
        finally:
            engine.dispose()


    def get_agent_config(self, name: str) -> dict :
        # blueprint file
        with self.agents_yaml.open("r") as fs:
            y = yaml.safe_load(fs)

        for _, section in enumerate(y["agents"]):
            if section["name"] != name: continue

            return { 
                "model_persona": section["persona"],
                "model_instructions": section["instructions"]
            }

        raise KeyError(f"Agent '{name}' not found.")


    def get_agent_token(self, agent_id: int) -> str:
        async def get_token() -> str:
            async with AvalonClient(base_url=BACKEND_URL) as client:
                return (await client.api.ui.get_token(agent_id=agent_id)).agentBearerToken

        return asyncio.run(get_token())


    def run_workflow(self, callback: Callable[[], Coroutine[Any, Any, None]], agent: dict, execution_id: int, payload: list | dict | None = None, **kwargs):
        self.prepare_client(agent, execution_id, payload, **kwargs)

        print(f"🚀 Starte Workflow-Skript")
        print(f"📡 Backend: {BACKEND_URL}")
        print("=" * 60)

        try:
            asyncio.run(callback())

            print("✅ Workflow erfolgreich beendet (Exit Code 0).")
        except Exception as e:
            print(f"❌ Fehler beim Ausführen des Skripts: {e}")


    def prepare_client(self, agent: dict, execution_id: int, payload: list | dict | None = None, **kwargs):
        agent_name = agent["name"]
        agent_id = int(agent["agent_id"] if "agent_id" in agent else agent["id"])
        agent_config = self.get_agent_config(agent_name)
        token = kwargs.get("bearer_token", None) or self.get_agent_token(agent_id)

        def get_kwarg(key: str, default: object):
            return { key: kwargs.get(key, default) }

        # Das Envelope, das Avalon normalerweise via stdin an den Workflow übergibt
        envelope = {
            "avalon": {
                "backend_url": BACKEND_URL,
                "bearer_token": token,
                "workflow_execution_id": execution_id,
                "model_persona": agent_config["model_persona"],
                "model_instructions": agent_config["model_instructions"],
                **get_kwarg("model_context", None),
                **get_kwarg("current_datetime", datetime.now().isoformat()),
            },
            "payload": payload or [],
        }

        envelope_json = json.dumps(envelope)
        fake_in = StringIO(envelope_json)
        sys.stdin = fake_in
