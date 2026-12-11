"""Shared Avalon configuration."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    """Static settings for the initial local development setup."""

    app_name: str = "Avalon Backend"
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
    embeddings_model_key: str = "avalon_embeddings"
    embeddings_model_keep_alive: str = "15m"
    semantic_search_extraction_model_key: str = "avalon_search_extraction_model"
    semantic_search_extraction_model_keep_alive: str = "15m"
    semantic_search_min_similarity: float = 0.5
    embedding_dimension: int = 768
    memory_min_similarity: float = 0.5
    memory_search_limit: int = 5


settings = Settings()

