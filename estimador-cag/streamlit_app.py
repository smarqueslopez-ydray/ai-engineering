"""Formulario del estimador con Streamlit (ejercicio de la Sesión 4).

Sustituye la interfaz de chat de la Sesión 3 por un formulario con parámetros
tipados: el usuario ya no escribe un prompt, solo describe el proyecto y elige
tipo, nivel de detalle y formato. El prompt lo compone el servicio IA con sus
plantillas.

Flujo de cada envío:
    1. El usuario rellena el formulario y pulsa "Generar estimación".
    2. Con esos valores se construye un EstimationRequest: Pydantic valida en el
       cliente antes de enviar nada (por ejemplo, la longitud de la descripción).
    3. Se hace POST al endpoint del servicio con ese JSON.
    4. Se muestra el texto de la respuesta y la versión del prompt usada.

Streamlit ya no llama al modelo: es un cliente HTTP del servicio FastAPI, que
tiene que estar arrancado. Desde la carpeta estimador-cag/, en dos terminales:
    uv run uvicorn app.main:app --reload
    uv run streamlit run streamlit_app.py

Note:
    Dentro de st.form, cambiar un widget no vuelve a ejecutar el script: solo
    se ejecuta al pulsar el botón de envío, con todos los valores a la vez.
"""

import os

import httpx
import streamlit as st
from pydantic import ValidationError

from app.schemas.estimation import (
    DetailLevel,
    EstimationRequest,
    EstimationResponse,
    OutputFormat,
    ProjectType,
)

# URL del endpoint. Se puede cambiar con la variable de entorno ESTIMATOR_API_URL
# (por ejemplo, si el servicio corre en otro puerto o en otra máquina).
API_URL = os.getenv("ESTIMATOR_API_URL", "http://localhost:8000/api/v1/estimate")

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

# --- Página ----------------------------------------------------------------------
st.set_page_config(page_title="Estimador", page_icon="📊")
st.title("Estimador de proyectos")
st.caption("Describe el proyecto, elige cómo quieres la estimación y genera.")

# --- Formulario ------------------------------------------------------------------
with st.form("estimation_form"):
    description = st.text_area(
        "Descripción del proyecto",
        placeholder="Qué hay que construir, para quién, funcionalidades clave...",
        max_chars=2000,
        height=200,
    )
    # Los widgets reciben directamente los miembros del enum; format_func solo
    # cambia el texto que se ve.
    project_type = st.selectbox(
        "Tipo de proyecto",
        options=list(ProjectType),
        format_func=PROJECT_TYPE_LABELS.get,
    )
    detail_level = st.radio(
        "Nivel de detalle",
        options=list(DetailLevel),
        index=1,
        format_func=DETAIL_LEVEL_LABELS.get,
        horizontal=True,
    )
    output_format = st.selectbox(
        "Formato de salida",
        options=list(OutputFormat),
        format_func=OUTPUT_FORMAT_LABELS.get,
    )
    submitted = st.form_submit_button("Generar estimación", type="primary")

# --- Envío -----------------------------------------------------------------------
if submitted:
    # 1. Validación en el cliente con el mismo schema que usa el servicio.
    try:
        request = EstimationRequest(
            description=description,
            project_type=project_type,
            detail_level=detail_level,
            output_format=output_format,
        )
    except ValidationError:
        st.error("La descripción debe tener entre 20 y 2000 caracteres.")
        st.stop()

    # 2. POST al servicio. model_dump(mode="json") deja los enums como su valor
    #    ("mobile_app"), que es lo que espera la API. El timeout es largo porque
    #    generar la estimación puede tardar bastante. El error se muestra fuera
    #    del bloque del spinner: si st.stop() se llamara dentro, el spinner se
    #    quedaría en pantalla junto al mensaje de error.
    error = None
    with st.spinner("Generando la estimación..."):
        try:
            http_response = httpx.post(
                API_URL, json=request.model_dump(mode="json"), timeout=120.0
            )
            http_response.raise_for_status()
        except httpx.HTTPError as exc:
            error = exc
    if error:
        st.error(f"No se pudo obtener la estimación: {error}")
        st.stop()

    # 3. La respuesta también se valida con su schema antes de pintarla.
    response = EstimationResponse.model_validate(http_response.json())
    st.markdown(response.text)
    st.caption(f"Versión del prompt: {response.prompt_version}")
