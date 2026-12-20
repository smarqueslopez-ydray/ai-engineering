"""Un turno de estimación dentro de una sesión de conversación.

Orquesta las piezas de la Sesión 5 para que el router siga siendo fino:
plantillas v2 con la metadata, historial con ventana deslizante, llamada al
LLM y actualización de la metadata con el extractor.
"""

import logging

from app.prompts.loader import render_session_prompt
from app.schemas.estimation import DetailLevel, OutputFormat, ProjectType
from app.services import llm_service, metadata_extractor
from app.sessions import Session

logger = logging.getLogger(__name__)

# Versión de las plantillas de estimación que usan las sesiones.
SESSION_PROMPT_VERSION = "v2"


async def estimate_turn(
    session: Session,
    transcript: str,
    project_type: ProjectType,
    detail_level: DetailLevel,
    output_format: OutputFormat,
) -> str:
    """Ejecuta un turno: estima, guarda el turno y actualiza la metadata.

    Pasos, en este orden:
    1. Renderiza el prompt v2 con la metadata actual de la sesión.
    2. Construye los mensajes: system, turnos anteriores (ventana) y la
       pregunta nueva.
    3. Llama al LLM.
    4. Guarda el turno en el historial, solo si la llamada ha ido bien. Como
       mensaje del usuario se guarda el user renderizado, que es lo que vio
       el modelo.
    5. Actualiza la metadata con el extractor. Si el extractor falla, se
       devuelve la estimación igualmente y se conserva la metadata anterior:
       la estimación, que es lo que pidió el cliente, ya está hecha.

    Args:
        session: Sesión del cliente (se modifica: historial y metadata).
        transcript: Mensaje del cliente en este turno.
        project_type: Tipo de proyecto.
        detail_level: Nivel de detalle de la estimación.
        output_format: Formato de la respuesta.

    Returns:
        La estimación generada, en texto libre (Markdown).

    Raises:
        openai.APIError: Si falla la llamada de estimación (se propaga, como
            en POST /api/v1/estimate).
    """
    system_prompt, user_prompt = render_session_prompt(
        transcript=transcript,
        project_type=project_type,
        detail_level=detail_level,
        output_format=output_format,
        metadata=session.metadata,
        version=SESSION_PROMPT_VERSION,
    )
    messages = session.history.to_messages_list(system_prompt, user_prompt)

    # A través del módulo, para poder sustituirla en los tests.
    text = await llm_service.complete_chat(messages)
    session.history.add_turn(user_prompt, text)

    try:
        session.metadata = await metadata_extractor.update_metadata(
            session.metadata, transcript, text
        )
    except Exception:
        logger.exception(
            "Falló el extractor de metadata en la sesión %s; se conserva la "
            "metadata anterior",
            session.session_id,
        )
    return text
