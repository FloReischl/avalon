import avalon.backend.main as main


def test_startup_does_not_validate_configured_ollama_models() -> None:
    assert not hasattr(main, "validate_configured_llms")
