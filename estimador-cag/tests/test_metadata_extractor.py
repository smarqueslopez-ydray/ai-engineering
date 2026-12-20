"""Tests del extractor de metadata (app/services/metadata_extractor.py).

Sustituyen complete_structured por una función falsa: no se llama a ninguna
API.
"""

import pytest

from app.services import llm_service
from app.services.metadata_extractor import merge_metadata, update_metadata
from app.sessions import ProjectMetadata


def test_empty_field_does_not_erase_a_known_value():
    """Si el extractor devuelve un campo vacío, se conserva el anterior."""
    current = ProjectMetadata(project_name="PadelGo", assumed_team_size=4)
    extracted = ProjectMetadata(
        project_name=None, assumed_team_size=5, mentioned_technologies=["iOS"]
    )

    merged = merge_metadata(current, extracted)

    assert merged.project_name == "PadelGo"
    assert merged.assumed_team_size == 5
    assert merged.mentioned_technologies == ["iOS"]
    assert merged.agreed_scope is None


@pytest.mark.anyio
async def test_update_metadata_sends_current_metadata_and_the_turn(monkeypatch):
    """El extractor recibe la metadata actual, la pregunta y la respuesta."""
    received = []

    async def fake_complete_structured(messages, response_model):
        received.append(messages)
        return response_model(mentioned_technologies=["Stripe"])

    monkeypatch.setattr(llm_service, "complete_structured", fake_complete_structured)
    current = ProjectMetadata(project_name="PadelGo")

    updated = await update_metadata(
        current, "Añadimos pagos con Stripe.", "Estimación con Stripe."
    )

    user_prompt = received[0][1]["content"]
    assert '"project_name": "PadelGo"' in user_prompt
    assert "Añadimos pagos con Stripe." in user_prompt
    assert "Estimación con Stripe." in user_prompt
    assert updated.project_name == "PadelGo"
    assert updated.mentioned_technologies == ["Stripe"]
