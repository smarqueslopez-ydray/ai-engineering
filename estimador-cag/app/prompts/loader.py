"""Carga y renderiza las plantillas Jinja2 de los prompts.

Los prompts viven como archivos versionados en app/prompts/<tarea>/<versión>/,
no como strings dentro del código. Este módulo es el único que sabe dónde están
y cómo se renderizan: el resto del código solo pide "el prompt de estimación en
la versión X" y recibe los mensajes listos para el modelo.
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.context.examples import HOURLY_RATES
from app.schemas.estimation import (
    DetailLevel,
    EstimationRequest,
    OutputFormat,
    ProjectType,
)
from app.sessions import ProjectMetadata

# Carpeta raíz de las plantillas (la de este archivo). Las rutas de las
# plantillas, incluidas las de {% include %}, son relativas a ella.
PROMPTS_DIR = Path(__file__).parent

# Se crea una sola vez y se reutiliza en cada render.
#   - StrictUndefined: si una plantilla usa una variable que no se le pasa, da
#     error en vez de dejar un hueco vacío en el prompt (que nadie vería).
#   - trim_blocks y lstrip_blocks: las líneas con {% if %}, {% for %}... no
#     dejan saltos de línea ni espacios sueltos en el texto final.
# No se activa autoescape: el resultado es texto para un LLM, no HTML.
env = Environment(
    loader=FileSystemLoader(PROMPTS_DIR),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_estimation_prompt(
    request: EstimationRequest, version: str = "v1"
) -> tuple[str, str]:
    """Renderiza el prompt de estimación en la versión indicada.

    Args:
        request: Parámetros del formulario (descripción, tipo de proyecto,
            nivel de detalle y formato de salida).
        version: Carpeta de la versión de las plantillas (por ejemplo, "v1").
            Cambiar de versión no obliga a tocar nada más del código.

    Returns:
        Tupla (system, user) con los dos mensajes listos para enviar al
        modelo, por separado.

    Raises:
        jinja2.TemplateNotFound: Si no existe esa versión de las plantillas.
        jinja2.UndefinedError: Si una plantilla usa una variable que no se le
            pasa (StrictUndefined).
    """
    # Los enums se pasan por su valor ("phases_table"), que es lo que comparan
    # las plantillas en sus {% if %}.
    context = {
        "description": request.description,
        "project_type": request.project_type.value,
        "detail_level": request.detail_level.value,
        "output_format": request.output_format.value,
        "hourly_rates": HOURLY_RATES,
    }
    template_dir = f"estimation/{version}"
    system = env.get_template(f"{template_dir}/system.j2").render(context)
    user = env.get_template(f"{template_dir}/user.j2").render(context)
    return system, user


# --- Sesiones (Sesión 5) -----------------------------------------------------
# Etiquetas con las que cada campo de ProjectMetadata aparece en el prompt.
METADATA_LABELS = {
    "project_name": "Nombre del proyecto",
    "assumed_team_size": "Tamaño del equipo (personas)",
    "mentioned_technologies": "Tecnologías mencionadas",
    "agreed_scope": "Alcance acordado",
}


def metadata_facts(metadata: ProjectMetadata) -> list[tuple[str, str]]:
    """Convierte la metadata en pares (etiqueta, valor) para el prompt.

    Solo incluye los campos con valor. Con la metadata vacía devuelve una
    lista vacía, que la plantilla muestra como "Sin datos todavía". Se pasa
    así, y no el objeto, porque un objeto Pydantic siempre es verdadero en un
    {% if %} aunque no tenga datos, y con StrictUndefined preguntar por una
    clave que no existe da error.

    Args:
        metadata: Metadata actual de la sesión.

    Returns:
        Lista de pares (etiqueta, valor en texto), en el orden de los campos.
    """
    facts = []
    for field, label in METADATA_LABELS.items():
        value = getattr(metadata, field)
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, list):
            value = ", ".join(value)
        facts.append((label, str(value)))
    return facts


def render_session_prompt(
    transcript: str,
    project_type: ProjectType,
    detail_level: DetailLevel,
    output_format: OutputFormat,
    metadata: ProjectMetadata,
    version: str = "v2",
) -> tuple[str, str]:
    """Renderiza el prompt de estimación de un turno de sesión.

    El system lleva el bloque <project_metadata> con la metadata actual (se
    regenera en cada turno) y el user, la transcripción del turno.

    Args:
        transcript: Mensaje del cliente en este turno (con los adjuntos ya
            extraídos, si los hay).
        project_type: Tipo de proyecto.
        detail_level: Nivel de detalle de la estimación.
        output_format: Formato de la respuesta.
        metadata: Metadata actual de la sesión.
        version: Carpeta de la versión de las plantillas.

    Returns:
        Tupla (system, user) con los dos mensajes renderizados.

    Raises:
        jinja2.TemplateNotFound: Si no existe esa versión de las plantillas.
        jinja2.UndefinedError: Si una plantilla usa una variable que no se le
            pasa (StrictUndefined).
    """
    context = {
        "transcript": transcript,
        "project_type": project_type.value,
        "detail_level": detail_level.value,
        "output_format": output_format.value,
        "hourly_rates": HOURLY_RATES,
        "project_facts": metadata_facts(metadata),
    }
    template_dir = f"estimation/{version}"
    system = env.get_template(f"{template_dir}/system.j2").render(context)
    user = env.get_template(f"{template_dir}/user.j2").render(context)
    return system, user


def render_metadata_extraction_prompt(
    current: ProjectMetadata,
    user_message: str,
    assistant_message: str,
    version: str = "v1",
) -> tuple[str, str]:
    """Renderiza el prompt del extractor de metadata.

    El extractor recibe siempre la metadata que ya se conocía, para que
    devuelva la completa y no pierda lo dicho en turnos anteriores.

    Args:
        current: Metadata conocida antes de este turno.
        user_message: Mensaje del cliente en el último turno.
        assistant_message: Respuesta del modelo en el último turno.
        version: Carpeta de la versión de las plantillas.

    Returns:
        Tupla (system, user) con los dos mensajes renderizados.
    """
    context = {
        "current_metadata": current.model_dump_json(indent=2),
        "user_message": user_message,
        "assistant_message": assistant_message,
    }
    template_dir = f"metadata_extraction/{version}"
    system = env.get_template(f"{template_dir}/system.j2").render(context)
    user = env.get_template(f"{template_dir}/user.j2").render(context)
    return system, user
