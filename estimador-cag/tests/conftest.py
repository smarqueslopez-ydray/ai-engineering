"""Fixtures compartidas de los tests de integración de la API.

- client: un httpx.AsyncClient que habla con la app de FastAPI en memoria
  (ASGITransport), sin levantar servidor ni ocupar puertos.
- fake_llm: sustituye las dos funciones que llaman al proveedor
  (complete_chat y complete_structured) por otras falsas que registran lo
  que reciben. Así los tests no pagan llamadas y pueden comprobar qué se
  habría enviado al modelo.
"""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services import llm_service

# Parámetros tipados que se mandan en cada turno (los mismos en todos los tests).
FORM_PARAMS = {
    "project_type": "mobile_app",
    "detail_level": "summary",
    "output_format": "phases_table",
}


@pytest.fixture
async def client():
    """Cliente HTTP asíncrono contra la app, sin servidor.

    El timeout es largo para los tests marcados con "llm", que llaman al
    modelo real.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test", timeout=120.0
    ) as http_client:
        yield http_client


class FakeLLM:
    """LLM falso: registra los mensajes y devuelve respuestas preparadas.

    Attributes:
        chat_calls: Mensajes recibidos en cada llamada de estimación, en
            orden.
        metadata_queue: Metadata que devolverá el extractor en cada llamada,
            en orden. Si se vacía, devuelve una metadata vacía.
    """

    def __init__(self) -> None:
        """Crea el LLM falso sin llamadas registradas."""
        self.chat_calls: list[list[dict[str, str]]] = []
        self.metadata_queue: list = []

    async def complete_chat(self, messages: list[dict[str, str]]) -> str:
        """Registra los mensajes y devuelve una estimación numerada."""
        self.chat_calls.append([dict(message) for message in messages])
        return f"## Estimación: falsa número {len(self.chat_calls)}"

    async def complete_structured(self, messages, response_model):
        """Devuelve la siguiente metadata preparada, o una vacía."""
        if self.metadata_queue:
            return self.metadata_queue.pop(0)
        return response_model()


@pytest.fixture
def fake_llm(monkeypatch) -> FakeLLM:
    """Sustituye las llamadas al proveedor por un FakeLLM."""
    fake = FakeLLM()
    monkeypatch.setattr(llm_service, "complete_chat", fake.complete_chat)
    monkeypatch.setattr(llm_service, "complete_structured", fake.complete_structured)
    return fake
