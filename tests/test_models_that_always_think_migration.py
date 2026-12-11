import yaml

from tests.conftest import SEED_FILE

MODELS_THAT_ALWAYS_THINK = [
    "anthropic/claude-sonnet-5.5",
    "anthropic/claude-opus-5.5",
    "anthropic/claude-fable-5.2",
]


def test_the_seed_lists_sonnet_opus_and_fable() -> None:
    seed = yaml.safe_load(SEED_FILE.read_text())

    assert seed["models_that_always_think"] == MODELS_THAT_ALWAYS_THINK
