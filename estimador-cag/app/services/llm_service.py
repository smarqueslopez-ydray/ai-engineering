"""Servicio de llamada al LLM: envía los mensajes al modelo y devuelve el texto.

Es la única pieza que habla con el proveedor (hace el papel del "wrapper" de
la Sesión 3). No compone prompts: los recibe ya renderizados desde las
plantillas (app/prompts/loader.py), como dos mensajes separados, system y user.

De momento solo se usa OpenAI (Chat Completions). El SDK de Anthropic está
instalado para añadirlo como segundo proveedor más adelante.
"""

from openai import OpenAI

from app.config import get_settings

# --- Cliente y configuración --------------------------------------------------
# Se crean una sola vez, al cargar el módulo, y se reutilizan en cada petición.
# La API key sale de la configuración (.env), nunca del código.
settings = get_settings()
client = OpenAI(api_key=settings.OPENAI_API_KEY)


# --- Llamada al LLM ------------------------------------------------------------
async def generate_estimation(system_prompt: str, user_prompt: str) -> str:
    """Genera una estimación a partir de los mensajes ya renderizados.

    Envía al modelo el system prompt (rol, reglas, ejemplos y formato) y el
    user prompt (la descripción del proyecto) como dos mensajes separados, no
    concatenados en uno: así el modelo distingue las instrucciones del sistema
    del contenido del usuario.

    Args:
        system_prompt: Mensaje con rol "system", renderizado desde system.j2.
        user_prompt: Mensaje con rol "user", renderizado desde user.j2.

    Returns:
        La estimación generada, en texto libre (Markdown).

    Raises:
        openai.APIError: Si la llamada a OpenAI falla. Casos típicos: API key
            inválida o caducada (401), límite de peticiones o de crédito
            superado (429) o modelo inexistente (404). De momento no se
            gestionan aquí: se propagan a quien llama.

    Note:
        Función async con el cliente síncrono OpenAI, así que la llamada
        bloquea el servidor mientras espera al modelo. Mejora pendiente: usar
        AsyncOpenAI y `await`.
    """
    response = client.chat.completions.create(
        model=settings.LLM_MODEL,
        # Límite de salida: si es demasiado bajo, la respuesta se corta.
        max_tokens=3000,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content
