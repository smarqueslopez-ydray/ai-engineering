"""Cliente Streamlit del estimador: conversación con memoria (Sesión 5).

En la Sesión 4 era un formulario sin estado: cada envío era una estimación
nueva. Ahora es una conversación: el cliente crea una sesión en la API al
cargar la página y, en cada turno, envía la transcripción, los parámetros
tipados y los adjuntos (PDF o Word). La API recuerda el historial y el
project_metadata, que se muestra en el panel lateral.

Flujo:
    1. Al cargar la página se crea una sesión (POST /api/v1/sessions) y su
       session_id se guarda en st.session_state.
    2. En cada turno se hace POST /api/v1/sessions/{session_id}/estimate con
       multipart/form-data: data= para los campos y files= para los adjuntos.
    3. Se añade el turno a la conversación de la página y se actualiza el
       panel de metadata con lo que devuelve la API.
    4. "Nueva conversación" crea otra sesión y vacía la página.

Streamlit es un cliente HTTP de la API, que tiene que estar arrancada. Desde la
carpeta estimador-cag/, en dos terminales:
    uv run uvicorn app.main:app --reload --reload-dir app
    uv run streamlit run streamlit_app.py

Note:
    Streamlit vuelve a ejecutar el script entero en cada interacción. Por eso
    el session_id, los turnos y la metadata viven en st.session_state, y la
    sesión solo se crea si todavía no existe: si no, cada clic abriría una
    sesión nueva.
"""

import os
from pathlib import Path

import httpx
import streamlit as st

from app.schemas.estimation import (
    TRANSCRIPT_MAX_LENGTH,
    TRANSCRIPT_MIN_LENGTH,
    DetailLevel,
    OutputFormat,
    ProjectType,
    SessionCreatedResponse,
    SessionEstimationResponse,
)
from app.sessions import ProjectMetadata

# URL base de la API. Se puede cambiar con la variable de entorno
# ESTIMATOR_API_BASE_URL (por ejemplo, si la API corre en otro puerto).
API_BASE_URL = os.getenv(
    "ESTIMATOR_API_BASE_URL", "http://localhost:8000/api/v1"
).rstrip("/")

# Generar la estimación (y extraer la metadata) puede tardar bastante.
ESTIMATE_TIMEOUT = 120.0

# Textos que ve el usuario para cada valor de los enums. El valor que viaja a la
# API sigue siendo el del enum (en inglés), por ejemplo "mobile_app".
PROJECT_TYPE_LABELS = {
    ProjectType.MOBILE_APP: "App móvil",
    ProjectType.WEB_SAAS: "Web / SaaS",
    ProjectType.INTERNAL_TOOL: "Herramienta interna",
    ProjectType.DATA_PIPELINE: "Pipeline de datos",
}
DETAIL_LEVEL_LABELS = {
    DetailLevel.SUMMARY: "Resumen",
    DetailLevel.MEDIUM: "Medio",
    DetailLevel.DETAILED: "Detallado",
}
OUTPUT_FORMAT_LABELS = {
    OutputFormat.PHASES_TABLE: "Tabla por fases",
    OutputFormat.LINE_ITEMS: "Partidas",
    OutputFormat.NARRATIVE: "Narrativa",
}

# Cómo se muestra cada campo de project_metadata en el panel lateral.
METADATA_LABELS = {
    "project_name": "Proyecto",
    "assumed_team_size": "Equipo (personas)",
    "mentioned_technologies": "Tecnologías",
    "agreed_scope": "Alcance acordado",
}

# Tipo MIME de cada adjunto admitido (la API decide por la extensión).
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ),
}


# --- Llamadas a la API -----------------------------------------------------------
def start_new_conversation() -> None:
    """Crea una sesión en la API y deja la página como recién abierta.

    Raises:
        httpx.HTTPError: Si la API no responde o devuelve un error.
    """
    response = httpx.post(f"{API_BASE_URL}/sessions", timeout=10.0)
    response.raise_for_status()
    created = SessionCreatedResponse.model_validate(response.json())
    st.session_state.session_id = created.session_id
    st.session_state.turns = []
    st.session_state.metadata = ProjectMetadata()


def error_detail(response: httpx.Response) -> str:
    """Saca el mensaje de error de una respuesta de FastAPI.

    Args:
        response: Respuesta con un código de error.

    Returns:
        El campo "detail" en texto (si es una lista de errores de validación,
        sus mensajes unidos) o, si no hay JSON, el cuerpo tal cual.
    """
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        return response.text
    if isinstance(detail, list):
        return "; ".join(str(error.get("msg", error)) for error in detail)
    return str(detail)


# --- Página ----------------------------------------------------------------------
st.set_page_config(page_title="Estimador", page_icon="📊")
st.title("Estimador de proyectos")
st.caption(
    "Cuéntale el proyecto, adjunta especificaciones si las tienes y ve "
    "refinando la estimación turno a turno."
)

# 1. Sesión al cargar la página (solo la primera vez: ver el Note del módulo).
if "session_id" not in st.session_state:
    try:
        start_new_conversation()
    except httpx.HTTPError as exc:
        st.error(f"No se pudo crear la sesión en la API ({API_BASE_URL}): {exc}")
        st.stop()

# --- Panel lateral: project_metadata y "Nueva conversación" ----------------------
with st.sidebar:
    st.header("Datos del proyecto")
    st.caption("Lo que la API recuerda del proyecto, actualizado en cada turno.")
    facts = []
    for field, label in METADATA_LABELS.items():
        value = getattr(st.session_state.metadata, field)
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, list):
            value = ", ".join(value)
        facts.append((label, value))
    if facts:
        for label, value in facts:
            st.markdown(f"**{label}:** {value}")
    else:
        st.info("Sin datos todavía.")

    st.divider()
    if st.button("Nueva conversación", use_container_width=True):
        try:
            start_new_conversation()
        except httpx.HTTPError as exc:
            st.error(f"No se pudo crear la sesión: {exc}")
        else:
            st.rerun()
    st.caption(f"Sesión: {st.session_state.session_id[:8]}…")

# --- Conversación ----------------------------------------------------------------
# Los turnos se guardan en la página solo para verlos: el historial que cuenta
# (el que viaja al modelo, con su ventana) es el de la API.
for turn in st.session_state.turns:
    with st.chat_message("user"):
        st.markdown(turn["transcript"])
        if turn["files"]:
            st.caption("Adjuntos: " + ", ".join(turn["files"]))
    with st.chat_message("assistant"):
        st.markdown(turn["text"])

# --- Parámetros (fuera del formulario, para que se conserven entre turnos) -------
# Los widgets reciben directamente los miembros del enum; format_func solo
# cambia el texto que se ve.
col_type, col_format = st.columns(2)
project_type = col_type.selectbox(
    "Tipo de proyecto",
    options=list(ProjectType),
    format_func=PROJECT_TYPE_LABELS.get,
)
output_format = col_format.selectbox(
    "Formato de salida",
    options=list(OutputFormat),
    format_func=OUTPUT_FORMAT_LABELS.get,
)
detail_level = st.radio(
    "Nivel de detalle",
    options=list(DetailLevel),
    index=1,
    format_func=DETAIL_LEVEL_LABELS.get,
    horizontal=True,
)

# --- Formulario del turno --------------------------------------------------------
# clear_on_submit: tras enviar, el texto y los adjuntos se vacían para el
# siguiente turno. Dentro de st.form, cambiar un widget no vuelve a ejecutar el
# script: solo se ejecuta al pulsar el botón, con todos los valores a la vez.
with st.form("turn_form", clear_on_submit=True):
    transcript = st.text_area(
        "Transcripción o mensaje",
        placeholder=(
            "Pega la transcripción de la reunión o escribe qué quieres ajustar "
            "de la estimación anterior..."
        ),
        max_chars=TRANSCRIPT_MAX_LENGTH,
        height=200,
    )
    uploaded_files = st.file_uploader(
        "Adjuntos (PDF o Word)",
        type=["pdf", "docx"],
        accept_multiple_files=True,
    )
    submitted = st.form_submit_button("Enviar", type="primary")

# --- Envío del turno -------------------------------------------------------------
if submitted:
    text = transcript.strip()
    if not TRANSCRIPT_MIN_LENGTH <= len(text) <= TRANSCRIPT_MAX_LENGTH:
        st.error(
            f"El mensaje debe tener entre {TRANSCRIPT_MIN_LENGTH} y "
            f"{TRANSCRIPT_MAX_LENGTH} caracteres."
        )
        st.stop()

    # multipart/form-data: los campos van en data= y los archivos en files=,
    # todos con el mismo nombre de campo ("attachments") para que la API los
    # reciba como una lista.
    data = {
        "transcript": text,
        "project_type": project_type.value,
        "detail_level": detail_level.value,
        "output_format": output_format.value,
    }
    files = [
        (
            "attachments",
            (
                uploaded.name,
                uploaded.getvalue(),
                MIME_TYPES.get(Path(uploaded.name).suffix.lower()),
            ),
        )
        for uploaded in uploaded_files or []
    ]

    # El error se muestra fuera del bloque del spinner: si st.stop() se llamara
    # dentro, el spinner se quedaría en pantalla junto al mensaje.
    error = None
    with st.spinner("Generando la estimación..."):
        try:
            http_response = httpx.post(
                f"{API_BASE_URL}/sessions/{st.session_state.session_id}/estimate",
                data=data,
                files=files or None,
                timeout=ESTIMATE_TIMEOUT,
            )
        except httpx.HTTPError as exc:
            error = f"No se pudo conectar con la API: {exc}"
    if error:
        st.error(error)
        st.stop()

    if http_response.status_code == 404:
        st.warning(
            "La sesión ya no existe en la API (se pierde si la API se reinicia). "
            "Pulsa «Nueva conversación» para empezar otra."
        )
        st.stop()
    if http_response.is_error:
        st.error(
            f"La API respondió {http_response.status_code}: "
            f"{error_detail(http_response)}"
        )
        st.stop()

    # La respuesta se valida con su schema antes de guardarla y pintarla.
    result = SessionEstimationResponse.model_validate(http_response.json())
    st.session_state.turns.append(
        {
            "transcript": text,
            "files": [uploaded.name for uploaded in uploaded_files or []],
            "text": result.text,
        }
    )
    st.session_state.metadata = result.project_metadata
    # Se vuelve a ejecutar el script para pintar el turno nuevo en la
    # conversación y la metadata nueva en el panel lateral.
    st.rerun()
