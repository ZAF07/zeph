from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.core.casual_planner import KNOWLEDGE_HEADING
from companion.core.knowledge_retrieval import (
    KnowledgeField,
    format_knowledge_entry,
    format_knowledge_fields,
)
from companion.core.models import (
    KnowledgeEntry,
    KnowledgeMisreading,
    KnowledgeNotWhen,
    KnowledgeOrigin,
    KnowledgeType,
    OwnTier,
    PracticeDose,
    PracticeObstacle,
    PracticeStep,
    ReflectionQuestion,
    Tier,
)
from companion.core.tiers import tier_status
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    ScriptedChatModel,
)
from tests.knowledge_pipeline.helpers import concept_item, example_item, practice_item
from tests.telegram_helpers import auth_headers, connect_telegram, owner_headers
from tests.test_features import maya_id
from tests.test_knowledge_base import answer
from tests.test_typed_knowledge import write_approved_folder

REFLECT_HEADINGS = ("Origins:", "Reflection questions:", "Misreadings:")
ACT_HEADINGS = ("Steps:", "Dose:", "Signs it's working:", "Obstacles:")
SAFETY_HEADING = "Not right when:"
CHANGED_AT = datetime(2026, 12, 6, tzinfo=UTC)


def every_field_entry() -> KnowledgeEntry:
    """A knowledge entry with every field filled, whatever its type."""
    return KnowledgeEntry(
        version_id=uuid4(),
        slug="every-field",
        name="Every field",
        type=KnowledgeType.PRACTICE,
        version=1,
        framework=None,
        definition="What it is, plainly.",
        explanation="More about it.",
        mechanism="How it works.",
        limitations=("When it doesn't fit.",),
        applicability=("When they brush past good things.",),
        sources=("A source (2020)",),
        origins=(KnowledgeOrigin(route="A route", looked_like="What it was like."),),
        reflection_questions=(
            ReflectionQuestion(question="What is yours?", about="x"),
        ),
        misreadings=(KnowledgeMisreading(misreading="Wrong.", correction="Right."),),
        steps=(PracticeStep(do="Breathe in.", how_long="1 minute", notice="Air."),),
        dose=PracticeDose(how_long="10 minutes", how_often="daily", try_for="2 weeks"),
        signs_its_working=("Calmer.",),
        obstacles=(
            PracticeObstacle(
                obstacle="Sleepy", feels_like="Drifting.", way_through="Sit."
            ),
        ),
        not_when=(KnowledgeNotWhen(situation="Panic.", why="It can make it worse."),),
    )


def headings_shown(written: str) -> set[str]:
    """Name the gated field headings in a written knowledge entry."""
    return {
        heading
        for heading in (*REFLECT_HEADINGS, *ACT_HEADINGS, SAFETY_HEADING)
        if heading in written.splitlines()
        or any(line.startswith(heading) for line in written.splitlines())
    }


@pytest.mark.parametrize(
    ("tier", "stage", "included"),
    [
        (Tier.UNDERSTAND, Tier.UNDERSTAND, True),
        (Tier.UNDERSTAND, Tier.REFLECT, False),
        (Tier.UNDERSTAND, Tier.ACT, False),
        (Tier.REFLECT, Tier.UNDERSTAND, True),
        (Tier.REFLECT, Tier.REFLECT, True),
        (Tier.REFLECT, Tier.ACT, False),
        (Tier.ACT, Tier.UNDERSTAND, True),
        (Tier.ACT, Tier.REFLECT, True),
        (Tier.ACT, Tier.ACT, True),
    ],
)
def test_each_tier_includes_its_own_stage_and_the_ones_below(
    tier: Tier, stage: Tier, included: bool
) -> None:
    assert tier.includes(stage) is included


def test_a_users_own_tier_overrides_everyones_and_without_one_they_follow_it() -> None:
    own = OwnTier(
        tier=Tier.ACT, changed_by_email="owner@example.com", changed_at=CHANGED_AT
    )

    assert tier_status(Tier.REFLECT, own).tier == Tier.ACT
    assert tier_status(Tier.REFLECT, None).tier == Tier.REFLECT
    assert tier_status(Tier.REFLECT, None).own is None


@pytest.mark.parametrize(
    ("tier", "step_reads", "expected"),
    [
        (Tier.UNDERSTAND, Tier.ACT, {SAFETY_HEADING}),
        (Tier.REFLECT, Tier.ACT, {*REFLECT_HEADINGS, SAFETY_HEADING}),
        (Tier.ACT, Tier.ACT, {*REFLECT_HEADINGS, *ACT_HEADINGS, SAFETY_HEADING}),
        (Tier.ACT, Tier.REFLECT, {*REFLECT_HEADINGS, SAFETY_HEADING}),
        (Tier.ACT, Tier.UNDERSTAND, {SAFETY_HEADING}),
        (Tier.REFLECT, Tier.UNDERSTAND, {SAFETY_HEADING}),
        (Tier.UNDERSTAND, Tier.UNDERSTAND, {SAFETY_HEADING}),
    ],
)
def test_fields_are_gated_by_the_tier_and_the_step_and_not_when_always_passes(
    tier: Tier, step_reads: Tier, expected: set[str]
) -> None:
    written = format_knowledge_entry(every_field_entry(), tier, step_reads)

    assert headings_shown(written) == expected
    for base in ("What it is:", "More about it:", "How it works:", "Sources:"):
        assert base in written
    assert "- Panic.: It can make it worse." in written


def test_the_act_fields_are_written_in_full() -> None:
    written = format_knowledge_entry(every_field_entry(), Tier.ACT, Tier.ACT)

    assert "1. Breathe in. (1 minute). Notice: Air." in written
    assert "Dose: 10 minutes, daily; try it for 2 weeks" in written
    assert "- Sleepy: Drifting. Way through: Sit." in written
    assert "- A route: What it was like." in written
    assert "- What is yours? (about x)" in written
    assert "- Wrong. What it says instead: Right." in written


def test_a_step_gets_only_the_fields_it_reads_and_not_when_always() -> None:
    written = format_knowledge_fields(
        every_field_entry(),
        Tier.ACT,
        frozenset({KnowledgeField.APPLICABILITY}),
    )

    assert written.splitlines()[0].startswith("Every field (practice, knowledge")
    assert "When it fits: When they brush past good things." in written
    assert headings_shown(written) == {SAFETY_HEADING}
    for left_out in ("What it is:", "More about it:", "How it works:", "Sources:"):
        assert left_out not in written


def test_a_field_above_the_users_tier_never_passes_even_when_a_step_reads_it() -> None:
    written = format_knowledge_fields(
        every_field_entry(),
        Tier.REFLECT,
        frozenset({KnowledgeField.ORIGINS, KnowledgeField.STEPS, KnowledgeField.DOSE}),
    )

    assert headings_shown(written) == {"Origins:", SAFETY_HEADING}


def everyone_tier(client: TestClient, admin: dict[str, str]) -> dict[str, Any]:
    """Read the Tier for everyone as an Admin."""
    response = client.get("/api/admin/tiers/everyone", headers=admin)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def set_everyone_tier(
    client: TestClient, admin: dict[str, str], tier: str
) -> dict[str, Any]:
    """Set the Tier for everyone as an Admin."""
    response = client.put(
        "/api/admin/tiers/everyone", json={"tier": tier}, headers=admin
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def user_tier(
    client: TestClient, admin: dict[str, str], user_id: str
) -> dict[str, Any]:
    """Read one User's Tier as an Admin."""
    response = client.get(f"/api/admin/users/{user_id}/tier", headers=admin)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def set_user_tier(
    client: TestClient, admin: dict[str, str], user_id: str, choice: str
) -> dict[str, Any]:
    """Set one User's Tier, or "default", as an Admin."""
    response = client.put(
        f"/api/admin/users/{user_id}/tier", json={"choice": choice}, headers=admin
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def own_tier_rows(engine: Engine, user_id: str) -> int:
    """Count the stored own Tiers of one User."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text("SELECT count(*) FROM user_tiers WHERE user_id = :user_id"),
            {"user_id": user_id},
        ).scalar_one()
    return count


def test_everyone_starts_on_understand_with_no_change_yet(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    admin = owner_headers(client, auth_verifier)

    assert everyone_tier(client, admin) == {
        "tier": "understand",
        "changed_by_email": None,
        "changed_at": None,
    }


def test_setting_the_tier_for_everyone_records_who_and_when(
    client: TestClient, auth_verifier: FakeAuthVerifier, clock: FakeClock
) -> None:
    admin = owner_headers(client, auth_verifier)
    clock.advance(timedelta(hours=1))

    changed = set_everyone_tier(client, admin, "reflect")

    assert changed == {
        "tier": "reflect",
        "changed_by_email": "owner@example.com",
        "changed_at": "2026-11-11T10:00:00Z",
    }
    assert everyone_tier(client, admin) == changed


def test_a_user_follows_everyones_tier_until_an_admin_sets_their_own(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    admin = owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)
    set_everyone_tier(client, admin, "reflect")

    following = user_tier(client, admin, user_id)
    own = set_user_tier(client, admin, user_id, "act")
    set_everyone_tier(client, admin, "understand")
    still_own = user_tier(client, admin, user_id)

    assert following["tier"] == "reflect"
    assert following["choice"] == "default"
    assert own["tier"] == "act"
    assert own["choice"] == "act"
    assert own["changed_by_email"] == "owner@example.com"
    assert still_own["tier"] == "act"
    assert still_own["everyone"] == "understand"


def test_setting_a_user_back_to_default_drops_their_own_tier(
    client: TestClient, auth_verifier: FakeAuthVerifier, engine: Engine
) -> None:
    admin = owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)
    set_user_tier(client, admin, user_id, "act")

    back = set_user_tier(client, admin, user_id, "default")
    set_everyone_tier(client, admin, "reflect")

    assert back == {
        "tier": "understand",
        "choice": "default",
        "everyone": "understand",
        "changed_by_email": None,
        "changed_at": None,
    }
    assert own_tier_rows(engine, user_id) == 0
    assert user_tier(client, admin, user_id)["tier"] == "reflect"


def test_choosing_everyones_tier_for_a_user_drops_their_own(
    client: TestClient, auth_verifier: FakeAuthVerifier, engine: Engine
) -> None:
    admin = owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)
    set_user_tier(client, admin, user_id, "act")

    matching = set_user_tier(client, admin, user_id, "understand")
    set_everyone_tier(client, admin, "reflect")

    assert matching["choice"] == "default"
    assert own_tier_rows(engine, user_id) == 0
    assert user_tier(client, admin, user_id)["tier"] == "reflect"


def test_the_users_list_and_the_users_own_me_and_home_show_their_tier(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    admin = owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)
    set_user_tier(client, admin, user_id, "reflect")

    listed = client.get("/api/admin/users", headers=admin).json()["users"]
    me = client.get("/api/me", headers=auth_headers(auth_verifier, "user_maya"))

    home = client.get("/api/home", headers=auth_headers(auth_verifier, "user_maya"))

    tiers = {user["id"]: user["tier"] for user in listed}
    assert tiers[user_id] == "reflect"
    assert set(tiers.values()) == {"reflect", "understand"}
    assert me.json()["tier"] == "reflect"
    assert home.json()["tier"] == "reflect"


def test_only_admins_can_see_or_change_tiers(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)
    maya = auth_headers(auth_verifier, "user_maya")

    responses = [
        client.get("/api/admin/tiers/everyone", headers=maya),
        client.put("/api/admin/tiers/everyone", json={"tier": "act"}, headers=maya),
        client.get(f"/api/admin/users/{user_id}/tier", headers=maya),
        client.put(
            f"/api/admin/users/{user_id}/tier", json={"choice": "act"}, headers=maya
        ),
    ]

    assert [response.status_code for response in responses] == [403] * 4


def test_an_unknown_tier_or_user_is_refused(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    admin = owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)

    unknown_everyone = client.put(
        "/api/admin/tiers/everyone", json={"tier": "default"}, headers=admin
    )
    unknown_choice = client.put(
        f"/api/admin/users/{user_id}/tier", json={"choice": "pro"}, headers=admin
    )
    unknown_user = client.put(
        f"/api/admin/users/{uuid4()}/tier", json={"choice": "act"}, headers=admin
    )

    assert unknown_everyone.status_code == 422
    assert unknown_choice.status_code == 422
    assert unknown_user.status_code == 404


def test_delete_my_data_keeps_a_users_tier_and_account_deletion_removes_it(
    client: TestClient, auth_verifier: FakeAuthVerifier, engine: Engine
) -> None:
    admin = owner_headers(client, auth_verifier)
    user_id = maya_id(client, auth_verifier)
    maya = auth_headers(auth_verifier, "user_maya")
    set_user_tier(client, admin, user_id, "act")

    assert client.delete("/api/me/data", headers=maya).status_code == 204
    kept = own_tier_rows(engine, user_id)
    assert client.delete("/api/me", headers=maya).status_code == 204

    assert kept == 1
    assert own_tier_rows(engine, user_id) == 0


ASK_ABOUT_ALL_THREE = (
    "I keep catastrophising; would a body scan or the dichotomy of control help?"
)


def planner_knowledge(
    client: TestClient, chat_model: ScriptedChatModel
) -> dict[str, str]:
    """Ask about all three entries and read each one as the Casual Planner saw it.

    Returns:
        Each entry's written text, by its name.
    """
    shown, _ = answer(client, chat_model, ASK_ABOUT_ALL_THREE, [1, 2, 3])
    entries = shown.split(KNOWLEDGE_HEADING)[1].strip().split("\n\n")
    written = {
        entry.split("] ", 1)[1].split(" (")[0]: entry
        for entry in entries
        if entry.startswith("[") and ", knowledge version " in entry
    }
    assert sum(" (practice, " in entry for entry in written.values()) == 1, shown
    return written


def test_each_tier_casual_planner_sees_only_its_knowledge_fields(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    tmp_path: Path,
) -> None:
    admin = owner_headers(client, auth_verifier)
    write_approved_folder(tmp_path, [example_item(), concept_item(), practice_item()])
    load_approved_knowledge(engine, tmp_path, embedder)
    connect_telegram(client, auth_verifier, chat_channel)
    user_id = maya_id(client, auth_verifier)

    understand = planner_knowledge(client, chat_model)
    set_user_tier(client, admin, user_id, "reflect")
    reflect = planner_knowledge(client, chat_model)
    set_user_tier(client, admin, user_id, "act")
    act = planner_knowledge(client, chat_model)

    assert headings_shown(understand["Body scan"]) == {SAFETY_HEADING}
    assert "What it is:" in understand["Body scan"]
    assert headings_shown(understand["Catastrophising"]) == set()
    assert headings_shown(understand["Dichotomy of control"]) == {SAFETY_HEADING}
    assert headings_shown(reflect["Body scan"]) == {SAFETY_HEADING}
    assert headings_shown(reflect["Catastrophising"]) == {"Origins:"}
    assert headings_shown(reflect["Dichotomy of control"]) == {
        "Reflection questions:",
        "Misreadings:",
        SAFETY_HEADING,
    }
    assert headings_shown(act["Body scan"]) == {*ACT_HEADINGS, SAFETY_HEADING}
    assert headings_shown(act["Catastrophising"]) == {"Origins:"}
