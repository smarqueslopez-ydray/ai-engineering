"""Tests de las plantillas del prompt de estimación (versión v1).

Prueban la plantilla, no el modelo: renderizan el prompt y comprueban su
contenido, sin llamar a ninguna API. Corren en milisegundos y sirven en CI.
"""

from app.prompts.loader import render_estimation_prompt
from app.schemas.estimation import (
    DetailLevel,
    EstimationRequest,
    OutputFormat,
    ProjectType,
)

DESCRIPTION = "App para reservar pistas de pádel en varios clubes, con pagos online."


def make_request(
    detail_level: DetailLevel = DetailLevel.MEDIUM,
    output_format: OutputFormat = OutputFormat.PHASES_TABLE,
) -> EstimationRequest:
    """Crea una petición válida, cambiando solo lo que necesita cada test."""
    return EstimationRequest(
        description=DESCRIPTION,
        project_type=ProjectType.MOBILE_APP,
        detail_level=detail_level,
        output_format=output_format,
    )


def test_user_prompt_wraps_description_in_project_description_block():
    """La descripción aparece literal dentro de <project_description>."""
    _, user = render_estimation_prompt(make_request())

    assert f"<project_description>\n{DESCRIPTION}\n</project_description>" in user


def test_phases_table_format_is_only_in_system_when_requested():
    """Con phases_table el system pide confidence_pct; con narrative, no."""
    system_table, _ = render_estimation_prompt(
        make_request(output_format=OutputFormat.PHASES_TABLE)
    )
    system_narrative, _ = render_estimation_prompt(
        make_request(output_format=OutputFormat.NARRATIVE)
    )

    assert "confidence_pct" in system_table
    assert "confidence_pct" not in system_narrative


def test_detailed_level_asks_for_assumptions_per_phase():
    """Con detailed se piden asunciones por fase; con summary, no."""
    instruction = "Para cada fase, lista las asunciones"

    system_detailed, _ = render_estimation_prompt(
        make_request(detail_level=DetailLevel.DETAILED)
    )
    system_summary, _ = render_estimation_prompt(
        make_request(detail_level=DetailLevel.SUMMARY)
    )

    assert instruction in system_detailed
    assert instruction not in system_summary
