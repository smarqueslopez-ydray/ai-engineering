"""Carga y renderiza las plantillas Jinja2 de los prompts.

Los prompts viven como archivos versionados en app/prompts/<tarea>/<versión>/,
no como strings dentro del código. Este módulo es el único que sabe dónde están
y cómo se renderizan: el resto del código solo pide "el prompt de estimación en
la versión X" y recibe los mensajes listos para el modelo.
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.context.examples import HOURLY_RATES
from app.schemas.estimation import EstimationRequest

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
