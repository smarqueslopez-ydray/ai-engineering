"""Schemas de request y response del endpoint de estimación.

Son el contrato entre el cliente (formulario de Streamlit) y el servicio IA. El
cliente ya no envía un texto libre para que el modelo lo interprete: envía los
parámetros del prompt (descripción, tipo de proyecto, nivel de detalle y
formato), y el servicio compone el prompt con una plantilla versionada.
"""

from enum import Enum

from pydantic import BaseModel, Field

from app.sessions import ProjectMetadata


class ProjectType(str, Enum):
    """Tipo de proyecto que se quiere estimar."""

    MOBILE_APP = "mobile_app"
    WEB_SAAS = "web_saas"
    INTERNAL_TOOL = "internal_tool"
    DATA_PIPELINE = "data_pipeline"


class DetailLevel(str, Enum):
    """Nivel de detalle de la estimación."""

    SUMMARY = "summary"
    MEDIUM = "medium"
    DETAILED = "detailed"


class OutputFormat(str, Enum):
    """Formato en que el modelo presenta la estimación."""

    PHASES_TABLE = "phases_table"
    LINE_ITEMS = "line_items"
    NARRATIVE = "narrative"


class EstimationRequest(BaseModel):
    """Cuerpo de la petición de estimación (los parámetros del prompt).

    Attributes:
        description: Descripción del proyecto, de 20 a 2000 caracteres. El
            mínimo evita llamar al LLM con un texto vacío; el máximo acota los
            tokens de entrada.
        project_type: Tipo de proyecto.
        detail_level: Nivel de detalle de la estimación.
        output_format: Formato de la respuesta.
    """

    description: str = Field(
        min_length=20,
        max_length=2000,
        description="Descripción del proyecto que se quiere estimar",
    )
    project_type: ProjectType
    detail_level: DetailLevel
    output_format: OutputFormat


class EstimationResponse(BaseModel):
    """Respuesta del endpoint de estimación.

    Attributes:
        text: Estimación generada por el LLM, en texto libre (Markdown).
        prompt_version: Versión de las plantillas con las que se compuso el
            prompt (por ejemplo, "v1"), para saber qué prompt generó cada
            respuesta.
    """

    text: str
    prompt_version: str


# --- Sesiones (Sesión 5) -----------------------------------------------------
# Límites del campo transcript del endpoint de sesión. Más amplio que
# description (20-2000): una transcripción de una reunión de 15-20 minutos
# ronda los 20 000 caracteres (unos 5000 tokens). El resto del contexto
# (historial) lo acota la ventana de MAX_TURNS.
TRANSCRIPT_MIN_LENGTH = 20
TRANSCRIPT_MAX_LENGTH = 20_000


class SessionCreatedResponse(BaseModel):
    """Respuesta de POST /api/v1/sessions.

    Attributes:
        session_id: Identificador (UUID v4) de la sesión nueva. El cliente lo
            manda en cada petición posterior.
    """

    session_id: str


class SessionEstimationResponse(EstimationResponse):
    """Respuesta de un turno de sesión.

    Hereda de EstimationResponse, así que respeta el schema existente (text y
    prompt_version) y le añade lo que necesita el cliente de una
    conversación.

    Attributes:
        session_id: Sesión a la que pertenece el turno.
        project_metadata: Metadata del proyecto tras este turno, para mostrarla
            en el cliente.
    """

    session_id: str
    project_metadata: ProjectMetadata
