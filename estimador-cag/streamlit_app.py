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

Panel lateral (nivel 3): muestra el contexto CAG que usa el modelo, en solo
lectura (el system prompt activo y las estimaciones de referencia, con el
resumen de la reunión y la estimación de cada ejemplo), y las métricas de la
última llamada: modelo, tokens de entrada, tokens de salida y latencia.

Reutiliza la lógica de app/services/llm_service.py: stream_estimation() usa el
mismo system prompt, cliente, modelo y límite de salida que el endpoint, y el
panel muestra ese mismo system prompt (build_system_prompt) y los ejemplos de
app/context/examples.py. La API key sale del .env (nunca del código), así que
hay que ejecutarlo desde la carpeta estimador-cag/:
    uv run streamlit run streamlit_app.py

Note:
    Streamlit vuelve a ejecutar este script de arriba abajo en cada
    interacción. Por eso el historial se guarda en st.session_state, que
    sobrevive a esas re-ejecuciones.
"""

import time

import streamlit as st

from app.context.examples import ESTIMATION_EXAMPLES
from app.services.llm_service import build_system_prompt, stream_estimation

# --- Página ----------------------------------------------------------------------
# set_page_config tiene que ser la primera llamada a Streamlit del script.
st.set_page_config(page_title="Estimador CAG", page_icon="📊", layout="wide")
st.title("Estimador CAG")
st.caption(
    "Estimación de proyectos de software a partir de transcripciones de reuniones, con arquitectura CAG"
)

# --- Panel lateral: contexto CAG (nivel 3) -------------------------------------
# Muestra, en solo lectura, la información que recibe el modelo en cada llamada.
# Cada bloque va en un desplegable cerrado para que el panel no sea eterno.
with st.sidebar:
    # El system prompt activo: el mismo que usan el endpoint y el chat. Ya
    # incluye los ejemplos de abajo, porque es lo que se envía al modelo.
    with st.expander(label="System Prompt", expanded=False):
        system_prompt = build_system_prompt()
        # Se pinta en Markdown por legibilidad; no se puede editar.
        st.markdown(system_prompt)

    # El contexto estático inyectado: cada estimación de referencia con las dos
    # partes que format_examples() mete en el prompt. El título sale de la
    # numeración, así que examples.py no necesita cambios.
    for number, example in enumerate(ESTIMATION_EXAMPLES, start=1):
        with st.expander(label=f"Ejemplo {number}", expanded=False):
            st.markdown("**Resumen de la reunión**")
            st.caption(example["meeting_summary"])
            st.markdown(example["estimation"])

# --- Historial de la conversación ----------------------------------------------
# Se crea solo la primera vez: si se creara en cada re-ejecución, se borraría.
# Cada mensaje tiene la misma forma que los de la API: {"role", "content"}.
if "messages" not in st.session_state:
    st.session_state.messages = []

# Métricas de la última llamada (nivel 3). Empieza en None: todavía no hay
# ninguna estimación. Se sustituye entera tras cada llamada.
if "last_metrics" not in st.session_state:
    st.session_state.last_metrics = None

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
        # Nivel 3: metrics se pasa vacío y stream_estimation() lo rellena con el
        # modelo y los tokens cuando llega el último fragmento, así que solo
        # tiene datos después de st.write_stream (cuando el stream termina).
        metrics = {}
        stream = stream_estimation(transcription, metrics)
        # st.write_stream pinta cada fragmento según llega (en Markdown, con
        # tablas y títulos) y, al terminar, devuelve el texto completo.
        # El tiempo se mide alrededor de st.write_stream porque la llamada a
        # OpenAI se hace al pedir el primer fragmento (es un generador): incluye
        # la espera al modelo y toda la generación.
        start = time.perf_counter()
        estimation = st.write_stream(stream)
        end = time.perf_counter()
        metrics["latency_ms"] = round((end - start) * 1000, 1)

    # Se guarda el texto completo, no el generador: el generador ya se ha
    # consumido y no se podría volver a pintar en la siguiente re-ejecución.
    st.session_state.messages.append({"role": "assistant", "content": estimation})
    # Las métricas van aparte, en session_state, para que sobrevivan a las
    # re-ejecuciones y no ensucien los mensajes (que tienen la forma de la API).
    st.session_state.last_metrics = metrics

# --- Panel lateral: métricas de la última llamada (nivel 3) --------------------
# Va al final del script a propósito: así se pinta después de procesar el mensaje
# nuevo y muestra las métricas de la llamada que acaba de terminar, no las de la
# anterior. Se vuelve a abrir st.sidebar y lo de aquí se añade al panel.
with st.sidebar, st.expander(label="Métricas", expanded=True):
    if not st.session_state.last_metrics:
        # Antes de la primera estimación (last_metrics es None) no hay datos.
        st.caption("Aparecerán al generar la primera estimación.")
    else:
        st.metric(label="Modelo", value=st.session_state.last_metrics["model"])
        st.metric(
            label="Tokens de entrada",
            value=st.session_state.last_metrics["input_tokens"],
        )
        st.metric(
            label="Tokens de salida",
            value=st.session_state.last_metrics["output_tokens"],
        )
        st.metric(
            label="Latencia (ms)", value=st.session_state.last_metrics["latency_ms"]
        )
