"""Tests del servicio de llamada al LLM (app/services/llm_service.py).

Sustituyen complete_chat, el único punto que llama al proveedor, por una
función falsa que registra los mensajes: no se llama a ninguna API.
"""

import pytest

from app.services import llm_service


@pytest.mark.anyio
async def test_generate_estimation_sends_system_and_user_to_complete_chat(
    monkeypatch,
):
    """La estimación sin estado envía exactamente [system, user]."""
    received = []

    async def fake_complete_chat(messages):
        received.append(messages)
        return "estimación falsa"

    monkeypatch.setattr(llm_service, "complete_chat", fake_complete_chat)

    text = await llm_service.generate_estimation("el system", "el user")

    assert text == "estimación falsa"
    assert received == [
        [
            {"role": "system", "content": "el system"},
            {"role": "user", "content": "el user"},
        ]
    ]
