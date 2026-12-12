"""Agent companion configuration contracts with synthetic data."""
from copy import deepcopy

import pytest
from pydantic import ValidationError

from avalon.backend.agents_config import AgentsConfig


def agent():
    return {
        "name": "Example", "key": "default", "persona": "P", "instructions": "I",
        "audio": {"voice": "test", "greeting": "greeting.wav"},
        "images": {"default": "default.png", "portrait": "portrait.png", "animations": [
            {"key": key, "category": "state", "sprite-set": f"{key}.png", "sprites": [[0, 0, 10, 20]]}
            for key in ("listening", "speaking", "thinking")
        ]},
    }


def test_companion_accepts_custom_animation():
    data = agent()
    data["images"]["animations"].append({"key": "wave", "category": "custom", "sprite-set": "wave.png", "sprites": [[0, 0, 5, 5]]})
    config = AgentsConfig.model_validate({"agents": [data]})
    assert config.agents[0].images.animations[-1].key == "wave"
    assert config.agents[0].images.animations[0].sprites[0].height == 20


@pytest.mark.parametrize("field", ["audio", "images"])
def test_companion_sections_required(field):
    data = agent()
    del data[field]
    with pytest.raises(ValidationError, match=field):
        AgentsConfig.model_validate({"agents": [data]})


@pytest.mark.parametrize("voice", [None, "", "   "])
def test_voice_is_required_and_nonempty(voice):
    data = agent()
    if voice is None:
        del data["audio"]["voice"]
    else:
        data["audio"]["voice"] = voice
    with pytest.raises(ValidationError):
        AgentsConfig.model_validate({"agents": [data]})


@pytest.mark.parametrize("field", ["default", "portrait", "greeting", "sprite-set"])
def test_companion_asset_paths_cannot_be_empty(field):
    data = agent()
    if field == "greeting":
        data["audio"][field] = ""
    elif field == "sprite-set":
        data["images"]["animations"][0][field] = ""
    else:
        data["images"][field] = ""
    with pytest.raises(ValidationError):
        AgentsConfig.model_validate({"agents": [data]})


@pytest.mark.parametrize("mutation", ["duplicate", "reserved", "missing", "invalid_sprite"])
def test_animation_validation(mutation):
    data = agent()
    animations = data["images"]["animations"]
    if mutation == "duplicate": animations.append(deepcopy(animations[0]))
    if mutation == "reserved": animations[0]["key"] = "standard"
    if mutation == "missing": animations.pop()
    if mutation == "invalid_sprite": animations[0]["sprites"] = [[0, 0, 0, 20]]
    with pytest.raises(ValidationError):
        AgentsConfig.model_validate({"agents": [data]})
