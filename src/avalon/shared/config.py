"""Shared Avalon configuration."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    """Static settings for the initial local development setup."""

    app_name: str = "Avalon Backend"
    music_db_path: str = "/media/flo/2TB_SSD/music/mp3db.sqlite3"
    frontend_dev_origin: str = "http://192.168.178.60:5173"
    default_language: str = "de"
    audio_wait_exceed_seconds: float = 0.7
    context_compression_trigger_percent: int = 75
    context_compression_target_percent: int = 25
    context_compression_acceptance_percent: int = 50
    context_compression_chars_per_token: int = 3
    context_compression_protected_roundtrips: int = 2
    context_compression_max_attempts: int = 3
    tool_summary_chunk_tokens: int = 3000
    tool_summary_max_chars: int = 10000
    tool_result_max_chars: int = 10000
    tool_result_backwalk_fraction: float = 0.2
    tts_engine: str = "faster_qwen3_tts"


    tts_idle_unload_seconds: float = 300.0
    embeddings_model_key: str = "avalon_embeddings"
    embeddings_model_keep_alive: str = "15m"
    semantic_search_extraction_model_key: str = "avalon_prompt_analysis"
    semantic_search_extraction_model_keep_alive: str = "15m"
    think_mode_decision_model_key: str = "avalon_prompt_analysis"
    think_mode_decision_model_keep_alive: str = "12h"
    think_mode_short_prompt_chars: int = 100
    think_mode_long_prompt_chars: int = 4000
    semantic_search_min_similarity: float = 0.5
    embedding_dimension: int = 768
    memory_min_similarity: float = 0.5
    memory_search_limit: int = 5


settings = Settings()

