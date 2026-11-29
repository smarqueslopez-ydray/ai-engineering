"""Interfaz de chat del estimador CAG con Streamlit (ejercicio de la Sesión 3).

Permite pegar la transcripción de una reunión y ver la estimación generada por
el LLM, escribiéndose en tiempo real, sin usar curl, Postman ni Swagger.

Flujo de cada mensaje:
    1. El usuario pega una transcripción en la caja del chat.
    2. Se guarda en el historial y se muestra en pantalla.
    3. stream_estimation() llama al modelo con el mismo system prompt que el
       endpoint CAG y solo esa transcripción (single-turn), en streaming.
    4. st.write_stream muestra la estimación fragmento a fragmento y, al
       terminar, el texto completo se guarda en el historial.

Reutiliza la lógica de app/services/llm_service.py: stream_estimation() usa el
mismo system prompt, cliente, modelo y límite de salida que el endpoint. La
API key sale del .env (nunca del código), así que hay que ejecutarlo desde la
carpeta estimador-cag/:
    uv run streamlit run streamlit_app.py

Note:
    Streamlit vuelve a ejecutar este script de arriba abajo en cada
    interacción. Por eso el historial se guarda en st.session_state, que
    sobrevive a esas re-ejecuciones.
"""

import streamlit as st

from app.services.llm_service import stream_estimation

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

    # Nivel 2: la estimación se muestra en streaming, mientras el modelo la escribe.
    with st.chat_message("assistant"):
        # stream_estimation() hace la llamada single-turn, igual que el endpoint:
        # al modelo solo llegan el system prompt y la última transcripción, no
        # todo el historial de la pantalla. Devuelve un generador de fragmentos.
        stream = stream_estimation(transcription)
        # st.write_stream pinta cada fragmento según llega (en Markdown, con
        # tablas y títulos) y, al terminar, devuelve el texto completo.
        estimation = st.write_stream(stream)

    # Se guarda el texto completo, no el generador: el generador ya se ha
    # consumido y no se podría volver a pintar en la siguiente re-ejecución.
    st.session_state.messages.append({"role": "assistant", "content": estimation})
