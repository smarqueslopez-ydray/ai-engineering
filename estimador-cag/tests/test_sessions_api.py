"""Tests de integración de las sesiones (paso 7 del enunciado).

Hablan con la API por HTTP (httpx.AsyncClient contra la app, sin servidor):
- (a) dos peticiones en la misma sesión y la metadata se actualiza;
- (b) un PDF cuyo contenido influye en la estimación (LLM real);
- (c) 8 turnos y el historial enviado al LLM nunca supera MAX_TURNS.

(a) y (c) usan el LLM falso (fake_llm): son gratis e instantáneos. (b) usa el
modelo real, porque solo así se comprueba que el adjunto influye: va marcado
con "llm" y se lanza con `uv run pytest -m llm`.
"""

import pytest

from app.config import get_settings
from app.sessions import ProjectMetadata
from tests.conftest import FORM_PARAMS
from tests.files import make_pdf


async def create_session(client) -> str:
    """Crea una sesión por la API y devuelve su id."""
    response = await client.post("/api/v1/sessions")
    assert response.status_code == 201
    return response.json()["session_id"]


async def send_turn(client, session_id: str, transcript: str, files=None) -> dict:
    """Envía un turno a la sesión y devuelve el JSON de la respuesta."""
    response = await client.post(
        f"/api/v1/sessions/{session_id}/estimate",
        data={"transcript": transcript, **FORM_PARAMS},
        files=files,
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.anyio
async def test_a_metadata_is_updated_between_two_turns(client, fake_llm):
    """(a) La metadata se actualiza y se acumula entre dos turnos."""
    fake_llm.metadata_queue = [
        ProjectMetadata(project_name="PadelGo"),
        ProjectMetadata(assumed_team_size=5),
    ]
    session_id = await create_session(client)

    first = await send_turn(
        client, session_id, "Somos PadelGo, queremos una app de reservas de pádel."
    )
    second = await send_turn(
        client, session_id, "El equipo que tenemos pensado es de 5 personas."
    )

    assert first["project_metadata"]["project_name"] == "PadelGo"
    assert first["project_metadata"]["assumed_team_size"] is None
    # El segundo turno conserva el nombre aunque el extractor no lo devuelva.
    assert second["project_metadata"]["project_name"] == "PadelGo"
    assert second["project_metadata"]["assumed_team_size"] == 5
    # Y el system del segundo turno ya lleva el nombre en <project_metadata>.
    first_system = fake_llm.chat_calls[0][0]["content"]
    second_system = fake_llm.chat_calls[1][0]["content"]
    assert "Sin datos todavía." in first_system
    assert "- Nombre del proyecto: PadelGo" in second_system


@pytest.mark.anyio
async def test_c_history_sent_to_llm_never_exceeds_max_turns(client, fake_llm):
    """(c) En 8 turnos, lo enviado al LLM nunca pasa de MAX_TURNS turnos."""
    max_turns = get_settings().MAX_TURNS
    session_id = await create_session(client)

    for n in range(1, 9):
        await send_turn(client, session_id, f"Turno {n}: ajustamos la estimación.")

    assert len(fake_llm.chat_calls) == 8
    for messages in fake_llm.chat_calls:
        roles = [message["role"] for message in messages]
        assert roles[0] == "system"
        assert roles.count("system") == 1
        # Turnos enviados = mensajes user (los anteriores más el nuevo).
        assert roles.count("user") <= max_turns

    last_call = fake_llm.chat_calls[-1]
    users = [m["content"] for m in last_call if m["role"] == "user"]
    assert len(users) == max_turns
    assert not any("Turno 1:" in content or "Turno 2:" in content for content in users)
    assert "Turno 8:" in users[-1]


@pytest.mark.llm
@pytest.mark.anyio
async def test_b_pdf_content_changes_the_estimation(client):
    """(b) Con el LLM real, un PDF adjunto cambia un campo concreto.

    Misma transcripción en dos sesiones; solo una lleva el PDF, que dice que
    el equipo será de 8 personas. El campo comprobado es assumed_team_size de
    la metadata: es un campo, no texto libre, así que el test es fiable.
    """
    transcript = (
        "Somos de PadelGo. Queremos una app móvil para iOS para reservar "
        "pistas de pádel en varios clubes, con pagos con Stripe."
    )
    pdf = make_pdf("Especificacion PadelGo: el equipo sera de 8 personas.")

    without_pdf = await send_turn(client, await create_session(client), transcript)
    with_pdf = await send_turn(
        client,
        await create_session(client),
        transcript,
        files=[("attachments", ("spec.pdf", pdf, "application/pdf"))],
    )

    assert with_pdf["project_metadata"]["assumed_team_size"] == 8
    assert without_pdf["project_metadata"]["assumed_team_size"] != 8
