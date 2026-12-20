"""Endpoints de sesión: conversación con memoria (Sesión 5).

Se registran con el prefijo /api/v1, como /api/v1/estimate (el enunciado
escribe las rutas sin prefijo).
"""

from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, status

from app.schemas.estimation import (
    TRANSCRIPT_MAX_LENGTH,
    TRANSCRIPT_MIN_LENGTH,
    DetailLevel,
    OutputFormat,
    ProjectType,
    SessionCreatedResponse,
    SessionEstimationResponse,
)
from app.services.session_estimation import SESSION_PROMPT_VERSION, estimate_turn
from app.sessions import create_session, get_session

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post(
    "",
    response_model=SessionCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create() -> SessionCreatedResponse:
    """Crea una sesión vacía y devuelve su session_id.

    Returns:
        El session_id (UUID v4) que el cliente manda en cada turno.
    """
    session = create_session()
    return SessionCreatedResponse(session_id=session.session_id)


@router.post("/{session_id}/estimate", response_model=SessionEstimationResponse)
async def estimate(
    session_id: str,
    transcript: Annotated[
        str,
        Form(
            min_length=TRANSCRIPT_MIN_LENGTH,
            max_length=TRANSCRIPT_MAX_LENGTH,
            description="Mensaje del cliente en este turno",
        ),
    ],
    project_type: Annotated[ProjectType, Form()],
    detail_level: Annotated[DetailLevel, Form()],
    output_format: Annotated[OutputFormat, Form()],
) -> SessionEstimationResponse:
    """Estima un turno de la conversación de una sesión.

    Recibe multipart/form-data (o application/x-www-form-urlencoded): la
    transcripción y los parámetros tipados en cada turno. El historial y la
    metadata se actualizan solos.

    Args:
        session_id: Sesión creada con POST /api/v1/sessions.
        transcript: Mensaje del cliente, de 20 a 20 000 caracteres.
        project_type: Tipo de proyecto.
        detail_level: Nivel de detalle de la estimación.
        output_format: Formato de la respuesta.

    Returns:
        La estimación, la versión del prompt, el session_id y la metadata del
        proyecto tras este turno.

    Raises:
        HTTPException: 404 si la sesión no existe.
    """
    session = get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"La sesión {session_id} no existe. Las sesiones viven en "
                "memoria y se pierden al reiniciar el servidor: crea una nueva "
                "con POST /api/v1/sessions."
            ),
        )
    text = await estimate_turn(
        session, transcript, project_type, detail_level, output_format
    )
    return SessionEstimationResponse(
        text=text,
        prompt_version=SESSION_PROMPT_VERSION,
        session_id=session.session_id,
        project_metadata=session.metadata,
    )
