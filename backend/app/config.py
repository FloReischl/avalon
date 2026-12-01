"""Central backend configuration."""

import logging
import asyncio
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class LlmConfig:
    """One selectable Ollama model."""

    key: str
    base_url: str
    model: str
    num_ctx: int
    tool_support: bool = False
    think_mode: bool | None = None


@dataclass(frozen=True, slots=True)
class Settings:
    """Static settings for the initial local development setup."""

    app_name: str = "Avalon Backend"
    api_host: str = "192.168.178.60"
    api_port: int = 8095
    api_base_url = f"http://{api_host}:{api_port}"
    music_db_path: str = "/media/flo/2TB_SSD/music/mp3db.sqlite3"
    frontend_dev_origin: str = "http://192.168.178.60:5173"
    default_language: str = "de"
    audio_wait_exceed_seconds: float = 1.0
    context_compression_trigger_tokens: int = 8_000
    context_compression_target_tokens: int = 6_000
    context_compression_chars_per_token: int = 3
    context_compression_protected_roundtrips: int = 2
    context_compression_max_attempts: int = 3
    tts_engine: str = "audio8" #"kokoro"
    tts_device: str = "auto"

    tts_chatterbox_reference_audio: str = "data/tts/chatterbox/frieda1.wav"
    tts_chatterbox_model_revision: str = "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18"

    tts_idle_unload_seconds: float = 300.0
    log_file_path: str = "/tmp/avalon/avalon.log"
    embedding_model: str = "nomic-embed-text:latest"
    embedding_dimension: int = 768
    memory_min_similarity: float = 0.5
    memory_search_limit: int = 5


settings = Settings()


class LogBufferHandler(logging.Handler):
    """Keep formatted log records for the current backend process."""

    def __init__(self) -> None:
        super().__init__()
        self.records: deque[tuple[int, str]] = deque(maxlen=500)
        self.sequence = 0
        self.subscribers: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = set()

    def emit(self, record: logging.LogRecord) -> None:
        self.sequence += 1
        self.records.append((self.sequence, self.format(record)))
        for loop, event in self.subscribers:
            loop.call_soon_threadsafe(event.set)

    def snapshot(self) -> tuple[list[tuple[int, str]], int]:
        with self.lock:
            return list(self.records), self.sequence

    def subscribe(self) -> asyncio.Event:
        event = asyncio.Event()
        with self.lock:
            self.subscribers.add((asyncio.get_running_loop(), event))
        return event

    def unsubscribe(self, event: asyncio.Event) -> None:
        with self.lock:
            self.subscribers.discard((asyncio.get_running_loop(), event))

    def since(self, sequence: int) -> list[tuple[int, str]] | None:
        with self.lock:
            if sequence > self.sequence or (self.records and sequence < self.records[0][0] - 1):
                return None
            return [record for record in self.records if record[0] > sequence]


log_buffer = LogBufferHandler()

def configure_logging() -> None:
    """Configure root logging to output all infos/errors to both stdout/stderr and log file."""
    log_path = Path(settings.log_file_path).expanduser()
    log_path.parent.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    if not any(isinstance(h, logging.FileHandler) for h in root_logger.handlers):
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler) for h in root_logger.handlers):
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    log_buffer.setFormatter(formatter)
    if log_buffer not in root_logger.handlers:
        root_logger.addHandler(log_buffer)

    # adjust lib loggings
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("httpcore2").setLevel(logging.WARNING)
