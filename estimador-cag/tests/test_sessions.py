"""Tests del estado de las sesiones (app/sessions.py).

Prueban la ventana deslizante, la metadata y el almacén sin FastAPI ni LLM:
corren en milisegundos.
"""

from app.sessions import (
    ConversationHistory,
    ProjectMetadata,
    create_session,
    get_session,
)

SYSTEM = "Eres un consultor de estimación."


def fill(history: ConversationHistory, turns: int) -> None:
    """Añade turnos numerados: "pregunta 1" / "respuesta 1", etc."""
    for n in range(1, turns + 1):
        history.add_turn(f"pregunta {n}", f"respuesta {n}")


def test_new_metadata_is_empty():
    """Una metadata nueva no tiene datos y cada una tiene su propia lista."""
    first = ProjectMetadata()
    second = ProjectMetadata()

    assert first.project_name is None
    assert first.assumed_team_size is None
    assert first.agreed_scope is None
    assert first.mentioned_technologies == []
    first.mentioned_technologies.append("FastAPI")
    assert second.mentioned_technologies == []


def test_window_after_8_turns_sends_last_5_plus_new_question():
    """Con 8 turnos y ventana de 6: system, turnos 4-8 y la pregunta nueva."""
    history = ConversationHistory(max_turns=6)
    fill(history, 8)

    messages = history.to_messages_list(SYSTEM, "pregunta 9")

    assert history.stored_turns == 5
    assert len(messages) == 1 + 5 * 2 + 1
    assert messages[0] == {"role": "system", "content": SYSTEM}
    assert messages[1] == {"role": "user", "content": "pregunta 4"}
    assert messages[-1] == {"role": "user", "content": "pregunta 9"}
    contents = [m["content"] for m in messages]
    assert "pregunta 3" not in contents
    assert "respuesta 3" not in contents


def test_window_never_exceeds_max_turns_counting_the_new_one():
    """En cada turno, los mensajes user enviados nunca pasan de max_turns."""
    history = ConversationHistory(max_turns=6)

    for n in range(1, 9):
        messages = history.to_messages_list(SYSTEM, f"pregunta {n}")
        user_messages = [m for m in messages if m["role"] == "user"]
        assert len(user_messages) <= 6
        history.add_turn(f"pregunta {n}", f"respuesta {n}")


def test_below_the_limit_nothing_is_discarded():
    """Con menos turnos que la ventana se envían todos, en orden."""
    history = ConversationHistory(max_turns=6)
    fill(history, 2)

    messages = history.to_messages_list(SYSTEM, "pregunta 3")

    assert [m["role"] for m in messages] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
    ]


def test_system_prompt_is_regenerated_on_each_call():
    """El system no se guarda: cada llamada lleva el que se le pasa."""
    history = ConversationHistory(max_turns=6)
    fill(history, 1)

    first = history.to_messages_list("system con metadata vacía", "pregunta 2")
    second = history.to_messages_list("system con metadata nueva", "pregunta 2")

    assert first[0]["content"] == "system con metadata vacía"
    assert second[0]["content"] == "system con metadata nueva"
    assert [m["role"] for m in second].count("system") == 1


def test_create_session_returns_unique_ids_and_get_finds_it():
    """Cada sesión nueva tiene su id y se recupera con get_session."""
    first = create_session()
    second = create_session()

    assert first.session_id != second.session_id
    assert get_session(first.session_id) is first
    assert get_session("no-existe") is None
    assert first.history.stored_turns == 0
    assert first.metadata == ProjectMetadata()
