"""Endpoint de estimación: recibe los parámetros del formulario y devuelve la estimación."""

from fastapi import APIRouter

from app.prompts.loader import render_estimation_prompt
from app.schemas.estimation import EstimationRequest, EstimationResponse
from app.services.llm_service import generate_estimation

router = APIRouter(tags=["estimations"])

# Versión de las plantillas de prompt que usa el endpoint (app/prompts/estimation/).
PROMPT_VERSION = "v1"


@router.post("/estimate", response_model=EstimationResponse)
async def estimate(request: EstimationRequest) -> EstimationResponse:
    """Genera una estimación de proyecto a partir de los parámetros del formulario.

    Router fino: FastAPI valida la petición con EstimationRequest, el loader
    compone el prompt con las plantillas de la versión PROMPT_VERSION y el
    servicio llama al modelo con los mensajes system y user por separado.

    Args:
        request: Descripción del proyecto, tipo, nivel de detalle y formato.

    Returns:
        La estimación en texto libre y la versión del prompt que la generó.
    """
    system_prompt, user_prompt = render_estimation_prompt(
        request, version=PROMPT_VERSION
    )
    text = await generate_estimation(system_prompt, user_prompt)
    return EstimationResponse(text=text, prompt_version=PROMPT_VERSION)
