"""Extractor de metadata: actualiza los hechos del proyecto tras cada turno.

Se eligió un LLM extractor en lugar de una heurística (regex): el nombre del
proyecto y sobre todo el alcance acordado son lenguaje libre que una regex no
entiende. Cuesta una llamada más por turno, con una salida corta (un JSON de
cuatro campos), y en los tests se sustituye igual que la estimación.
"""

from app.prompts.loader import render_metadata_extraction_prompt
from app.services import llm_service
from app.sessions import ProjectMetadata


def merge_metadata(
    current: ProjectMetadata, extracted: ProjectMetadata
) -> ProjectMetadata:
    """Combina la metadata anterior con la que devuelve el extractor.

    Red de seguridad: un campo que llega vacío no borra uno que ya tenía valor.
    Si el modelo "olvida" el nombre del proyecto, se conserva el anterior. El
    coste es que un dato no se puede borrar del todo, solo cambiar.

    Args:
        current: Metadata conocida antes de este turno.
        extracted: Metadata que devolvió el extractor.

    Returns:
        Metadata nueva: el valor extraído si lo hay y, si no, el anterior.
    """
    merged = {}
    for field in ProjectMetadata.model_fields:
        new_value = getattr(extracted, field)
        if new_value is None or new_value == "" or new_value == []:
            merged[field] = getattr(current, field)
        else:
            merged[field] = new_value
    return ProjectMetadata(**merged)


async def update_metadata(
    current: ProjectMetadata, user_message: str, assistant_message: str
) -> ProjectMetadata:
    """Actualiza la metadata del proyecto con lo dicho en el último turno.

    El extractor recibe la metadata actual, la pregunta y la respuesta del
    turno, y devuelve la metadata completa. Después se combina con la
    anterior (merge_metadata) para no perder datos.

    Args:
        current: Metadata conocida antes de este turno.
        user_message: Mensaje del cliente en el último turno.
        assistant_message: Respuesta del modelo en el último turno.

    Returns:
        La metadata actualizada.

    Raises:
        ValueError: Si el modelo no devuelve datos estructurados.
        openai.APIError: Si la llamada a OpenAI falla.
    """
    system, user = render_metadata_extraction_prompt(
        current, user_message, assistant_message
    )
    # Se llama a través del módulo (llm_service.complete_structured) para que
    # los tests puedan sustituir la función con monkeypatch.
    extracted = await llm_service.complete_structured(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        ProjectMetadata,
    )
    return merge_metadata(current, extracted)
