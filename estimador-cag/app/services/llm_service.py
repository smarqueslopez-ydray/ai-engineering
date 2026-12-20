"""Servicio de llamada al LLM: envía los mensajes al modelo y devuelve el texto.

Es la única pieza que habla con el proveedor (hace el papel del "wrapper" de
la Sesión 3). No compone prompts: los recibe ya renderizados desde las
plantillas (app/prompts/loader.py), como una lista de mensajes: system y user
en la estimación sin estado, y system más el historial en las sesiones.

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
async def complete_chat(messages: list[dict[str, str]]) -> str:
    """Envía una lista de mensajes al modelo y devuelve el texto de la respuesta.

    Es el único punto del código que llama al proveedor. Lo usan la estimación
    sin estado (generate_estimation) y las sesiones, que envían el historial
    completo. Por eso, en los tests basta con sustituir esta función para ver
    qué mensajes se enviarían, sin pagar llamadas.

    Args:
        messages: Mensajes en el formato de Chat Completions, con las claves
            "role" ("system", "user" o "assistant") y "content". El system va
            el primero.

    Returns:
        El texto generado por el modelo (Markdown).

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
        messages=messages,
    )
    return response.choices[0].message.content


async def generate_estimation(system_prompt: str, user_prompt: str) -> str:
    """Genera una estimación a partir de los mensajes ya renderizados.

    Envía al modelo el system prompt (rol, reglas, ejemplos y formato) y el
    user prompt (la descripción del proyecto) como dos mensajes separados, no
    concatenados en uno: así el modelo distingue las instrucciones del sistema
    del contenido del usuario.

    Args:
        system_prompt: Mensaje con rol "system", renderizado desde system.j2.
        user_prompt: Mensaje con rol "user", renderizado desde user.j2.

    Es la estimación sin estado de POST /api/v1/estimate: delega en
    complete_chat con solo esos dos mensajes.

    Returns:
        La estimación generada, en texto libre (Markdown).

    Raises:
        openai.APIError: Si la llamada a OpenAI falla (ver complete_chat).
    """
    return await complete_chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
