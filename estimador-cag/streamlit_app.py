"""Interfaz de chat del estimador CAG con Streamlit (ejercicio de la Sesión 3).

Permite pegar la transcripción de una reunión y ver la estimación generada por
el LLM sin usar curl, Postman ni Swagger.

Flujo de cada mensaje:
    1. El usuario pega una transcripción en la caja del chat.
    2. Se guarda en el historial y se muestra en pantalla.
    3. Se llama al modelo con el mismo system prompt que el endpoint CAG
       (build_system_prompt) y solo esa transcripción (single-turn).
    4. La estimación se muestra en Markdown y se guarda en el historial.

Reutiliza la lógica de app/services/llm_service.py: el system prompt, el
cliente de OpenAI y la configuración. La API key sale del .env (nunca del
código), así que hay que ejecutarlo desde la carpeta estimador-cag/:
    uv run streamlit run streamlit_app.py

Note:
    Streamlit vuelve a ejecutar este script de arriba abajo en cada
    interacción. Por eso el historial se guarda en st.session_state, que
    sobrevive a esas re-ejecuciones.
"""

import streamlit as st

from app.services.llm_service import build_system_prompt, client, settings

# --- Contexto CAG ----------------------------------------------------------------
# El mismo system prompt que usa el endpoint POST /api/v1/estimate: instrucciones,
# estimaciones de referencia, reglas y formato de salida.
system_prompt = build_system_prompt()

# --- Página ----------------------------------------------------------------------
# set_page_config tiene que ser la primera llamada a Streamlit del script.
st.set_page_config(page_title="Estimador CAG", page_icon="📊", layout="wide")
st.title("Estimador CAG")
st.caption(
    "Estimación de proyectos de software a partir de transcripciones de reuniones, con arquitectura CAG"
)

# --- Historial de la conversación ----------------------------------------------
# Se crea solo la primera vez: si se creara en cada re-ejecución, se borraría.
# Cada mensaje tiene la misma forma que los de la API: {"role", "content"}.
if "messages" not in st.session_state:
    st.session_state.messages = []

# Pinta los mensajes anteriores, cada uno con el avatar de su rol.
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- Nuevo mensaje ---------------------------------------------------------------
# chat_input devuelve el texto enviado, o None si todavía no se ha enviado nada.
if transcription := st.chat_input("Escribe tu transcripción"):
    # Se guarda y se pinta ya: el bucle del historial se ejecutó antes de que
    # llegara este mensaje.
    st.session_state.messages.append({"role": "user", "content": transcription})
    with st.chat_message("user"):
        st.markdown(transcription)

    # Nivel 1: se espera la respuesta completa (sin streaming todavía).
    with st.chat_message("assistant"):
        # Single-turn, igual que el endpoint: al modelo solo llegan el system
        # prompt y la última transcripción, no todo el historial de la pantalla.
        response = client.chat.completions.create(
            model=settings.LLM_MODEL,
            # Mismo límite de salida que el endpoint: si es bajo, la respuesta se corta.
            max_tokens=3000,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": transcription},
            ],
        )
        estimation = response.choices[0].message.content
        # st.markdown pinta las tablas y los títulos de la estimación.
        st.markdown(estimation)

    # Se guarda el texto (no el objeto de la respuesta) para volver a pintarlo.
    st.session_state.messages.append({"role": "assistant", "content": estimation})
