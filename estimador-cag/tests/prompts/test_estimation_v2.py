"""Tests de las plantillas del prompt de estimación de sesión (versión v2).

Prueban la plantilla, no el modelo: renderizan el prompt sin llamar a ninguna
API. Comprueban sobre todo el bloque <project_metadata>, vacío y con datos.
"""

from app.prompts.loader import render_session_prompt
from app.schemas.estimation import DetailLevel, OutputFormat, ProjectType
from app.sessions import ProjectMetadata

TRANSCRIPT = "Queremos una app para reservar pistas de pádel en varios clubes."


def render(metadata: ProjectMetadata) -> tuple[str, str]:
    """Renderiza el prompt v2 con parámetros fijos y la metadata indicada."""
    return render_session_prompt(
        transcript=TRANSCRIPT,
        project_type=ProjectType.MOBILE_APP,
        detail_level=DetailLevel.MEDIUM,
        output_format=OutputFormat.PHASES_TABLE,
        metadata=metadata,
    )


def test_empty_metadata_renders_empty_block():
    """Primera llamada: el bloque está, pero dice que no hay datos."""
    system, _ = render(ProjectMetadata())

    assert "<project_metadata>\nSin datos todavía.\n</project_metadata>" in system


def test_metadata_values_appear_in_the_block():
    """Con datos, cada campo aparece con su etiqueta; los vacíos, no."""
    metadata = ProjectMetadata(
        project_name="PadelGo",
        assumed_team_size=4,
        mentioned_technologies=["iOS", "Android", "Stripe"],
    )

    system, _ = render(metadata)
    block = system.split("<project_metadata>")[1].split("</project_metadata>")[0]

    assert "- Nombre del proyecto: PadelGo" in block
    assert "- Tamaño del equipo (personas): 4" in block
    assert "- Tecnologías mencionadas: iOS, Android, Stripe" in block
    assert "Alcance acordado" not in block
    assert "Sin datos todavía" not in block


def test_user_prompt_wraps_transcript_in_transcript_block():
    """La transcripción aparece literal dentro de <transcript>."""
    _, user = render(ProjectMetadata())

    assert f"<transcript>\n{TRANSCRIPT}\n</transcript>" in user
