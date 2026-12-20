# Estimador CAG

Servicio **FastAPI** que estima proyectos de software con un LLM. Desde la Sesión 5 es **conversacional**: cada cliente abre una **sesión** y la va refinando turno a turno con una **transcripción**, unos parámetros tipados (tipo de proyecto, nivel de detalle y formato de salida) y **adjuntos PDF o Word**. La API recuerda los últimos turnos (**historial con ventana deslizante**) y los hechos del proyecto (**`project_metadata`**). Incluye un **cliente Streamlit** que llama a la API.

El prompt no lo escribe el usuario: lo compone el servicio con **plantillas Jinja2 versionadas** (`app/prompts/`). Usa arquitectura **CAG (Cache Augmented Generation)**: unas pocas estimaciones de referencia y las tarifas de la empresa se inyectan directamente en el prompt de cada llamada. No hay base de datos ni *retrieval*; las sesiones viven en la memoria del proceso.

> Proyecto 1 del Máster AI Engineering (LIDR). Sesión 2: *Scaffolding del proyecto FastAPI*. Sesión 3: *Wrapper de interfaz conversacional* (Streamlit). Sesión 4: *Del chat a la interfaz de producto*. Sesión 5: *Memoria conversacional y contexto enriquecido*. Este README crece con cada ejercicio.

> **Para quien revise la Sesión 5:**
> - La rama es **`session_05_smarqueslopez`** (mi convención, como en la Sesión 4), no `pre-session-05`. Sale de `session_04_smarqueslopez`, así que es acumulativa.
> - Las rutas nuevas van **bajo `/api/v1`**, como `/api/v1/estimate`: `POST /api/v1/sessions` y `POST /api/v1/sessions/{session_id}/estimate`. El enunciado las escribe sin prefijo.
> - **Camino de adjuntos:** B, extracción local ([por qué](#camino-de-adjuntos-b-extracción-local)). **`project_metadata`:** LLM extractor ([por qué](#cómo-se-extrae-project_metadata-llm-extractor)).

## Estado

**Sesión 2 · Scaffolding**

| Paso | Qué | Estado |
|---|---|---|
| 1 | Proyecto con `uv`, dependencias y estructura de carpetas | ✅ |
| 2 | Configuración con variables de entorno (`config.py`, `.env.example`) | ✅ |
| 3 | Contexto estático: ejemplos de estimaciones previas | ✅ (en la Sesión 4 pasan a `examples.j2`) |
| 4 | Servicio de llamada al LLM | ✅ |
| 5 | Endpoint `POST /api/v1/estimate` | ✅ |
| 6 | Aplicación FastAPI (`/health`, Swagger) | ✅ |
| 7 | Verificación | ✅ |

**Sesión 3 · Interfaz conversacional con Streamlit:** chat con historial, *streaming* y panel lateral (niveles 1–3). ✅ **Sustituida en la Sesión 4** por el formulario.

**Sesión 4 · Del chat a la interfaz de producto**

| Parte | Qué | Estado |
|---|---|---|
| 1 | Schemas Pydantic (`EstimationRequest` con enums, `EstimationResponse`) y formulario `st.form` que hace POST a la API | ✅ (en la Sesión 5 el formulario pasa a ser una conversación) |
| 2 | Plantillas Jinja2 `v1/` (`system.j2`, `user.j2`, `examples.j2`) y `loader.py` | ✅ |
| 3 | Endpoint con mensajes `system` y `user` separados y `prompt_version` en la respuesta | ✅ |
| 4 | 3 tests de la plantilla (`tests/prompts/test_estimation_v1.py`) | ✅ |
| Bonus | `v2/`, `reference_projects` y log del prompt con structlog | No hechos (opcionales) |

**Sesión 5 · Memoria conversacional y contexto enriquecido**

| Paso | Qué | Estado |
|---|---|---|
| 1 | Estado de la sesión: `app/sessions.py` con `ProjectMetadata`, `ConversationHistory` y `Session`, en un diccionario del proceso | ✅ |
| 2 | `POST /api/v1/sessions` devuelve un `session_id` (UUID v4) | ✅ |
| 3 | `POST /api/v1/sessions/{session_id}/estimate` con `multipart/form-data` y adjuntos PDF/Word (camino B) | ✅ |
| 4 | Bloque `<project_metadata>` en el *system prompt* (plantillas `v2/`) y actualización con un LLM extractor | ✅ |
| 5 | Ventana deslizante: `MAX_TURNS = 6` configurable y `to_messages_list()` con el *system* regenerado | ✅ |
| 6 | Cliente Streamlit: sesión al cargar, adjuntos, panel de metadata y "Nueva conversación" | ✅ |
| 7 | Tests de integración (a), (b) y (c) con pytest y `httpx.AsyncClient` | ✅ |

## Puesta en marcha

### Requisitos

- Python **3.11+** (el proyecto fija 3.11 en `.python-version`)
- [uv](https://docs.astral.sh/uv/) como gestor de paquetes
- Una API key de **OpenAI**: de momento es el único proveedor implementado

### Instalación

Desde la carpeta `estimador-cag/`:

```bash
uv sync
```

### Configuración

1. Copia `.env.example` como `.env`, que **no se sube al repositorio**.
2. Pon la API key del proveedor que vayas a usar y ajusta el proveedor y el modelo.

| Variable | Descripción | Por defecto |
|---|---|---|
| `OPENAI_API_KEY` | API key de OpenAI | — (necesaria) |
| `ANTHROPIC_API_KEY` | API key de Anthropic. **Declarada, sin efecto todavía** (solo está implementado OpenAI) | — |
| `LLM_PROVIDER` | Proveedor. **Declarada, sin efecto todavía**: el servicio usa siempre OpenAI | `openai` |
| `LLM_MODEL` | Modelo de OpenAI, p. ej. `gpt-4o-mini` | `gpt-4o-mini` |
| `APP_ENV` | Entorno de ejecución | `development` |
| `LOG_LEVEL` | Nivel de logging. **Declarada, sin efecto todavía** (no se configura el *logging*) | `DEBUG` |
| `MAX_TURNS` | Turnos que se envían al LLM en cada llamada de una sesión, **contando el nuevo** (mínimo 1) | `6` |

La configuración se carga con Pydantic Settings (`app/config.py`) y se lee **una sola vez** por proceso, gracias a `@lru_cache`. **Si cambias el `.env`, reinicia el servidor**: `--reload` solo vigila `app/`, así que cambiar el `.env` no provoca una recarga.

El cliente Streamlit usa además la variable de entorno opcional `ESTIMATOR_API_BASE_URL` (por defecto `http://localhost:8000/api/v1`), por si la API corre en otro puerto o máquina. Sustituye a `ESTIMATOR_API_URL` de la Sesión 4, que apuntaba solo a `/estimate`.

#### Comprobar la configuración

Antes de arrancar el servidor, puedes comprobar que el `.env` se carga bien. Este comando **no muestra las keys**, solo si hay alguna:

```bash
uv run python -c "from app.config import get_settings; s = get_settings(); print(s.LLM_PROVIDER, s.LLM_MODEL, s.APP_ENV, s.LOG_LEVEL, s.MAX_TURNS, bool(s.OPENAI_API_KEY or s.ANTHROPIC_API_KEY))"
```

Salida esperada con los valores por defecto y una key configurada:

```
openai gpt-4o-mini development DEBUG 6 True
```

Si sale un `ValidationError`, consulta [Problemas frecuentes](#problemas-frecuentes).

### Arrancar la API

Desde la carpeta `estimador-cag/`, **no desde la raíz del repositorio**:

```bash
uv run uvicorn app.main:app --reload --reload-dir app
```

`--reload` reinicia el servidor cuando cambia el código, y `--reload-dir app` limita esa vigilancia a `app/`. Sin ella, uvicorn vigila también `.venv/` y puede reiniciarse solo cuando `uv` o el antivirus tocan las librerías (ver [Problemas frecuentes](#problemas-frecuentes)). Ojo: **cada reinicio borra las sesiones**, que viven en memoria.

Cuando aparezca `Application startup complete.`, el servicio está en `http://127.0.0.1:8000`:

| URL | Qué hace |
|---|---|
| http://127.0.0.1:8000/health | Comprueba que responde: `{"status": "healthy"}` |
| http://127.0.0.1:8000/docs | Swagger: probar los endpoints con **Try it out** |
| http://127.0.0.1:8000/redoc | Documentación en formato ReDoc |

Prueba de una sesión con `curl` (bash o Git Bash). Primero se crea la sesión y después se envía un turno con un adjunto:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/sessions
# {"session_id":"6eb8e25c-..."}

curl -X POST http://127.0.0.1:8000/api/v1/sessions/<session_id>/estimate \
  -F "transcript=Somos PadelGo. Queremos una app movil para reservar pistas de padel con pagos online." \
  -F project_type=mobile_app \
  -F detail_level=summary \
  -F output_format=phases_table \
  -F "attachments=@especificacion.pdf"
```

El campo `attachments` se puede repetir para enviar varios archivos, u omitir. La estimación sin estado de la Sesión 4 sigue funcionando:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/estimate \
  -H "Content-Type: application/json" \
  -d '{"description": "Landing page con formulario de contacto, blog con editor WYSIWYG y conexion con HubSpot. El cliente ya tiene el Figma; plazo ideal de 4 semanas.", "project_type": "web_saas", "detail_level": "medium", "output_format": "phases_table"}'
```

> En **PowerShell** estos `curl` no funcionan tal cual (las `\` y las comillas son de bash). En Windows lo más cómodo es Swagger (`/docs`), el cliente Streamlit o Git Bash.
>
> En Git Bash, **no escribas tildes ni eñes dentro de `-d '...'` ni de `-F "..."`**: se envían con otra codificación. Si las necesitas, guarda el texto en un archivo UTF-8 y usa `--data-binary @archivo.json` o `-F "transcript=<archivo.txt"`. Swagger y Streamlit no tienen este problema.

### Cliente (Streamlit)

El cliente **llama a la API**, así que necesita el servidor FastAPI arrancado. En una **segunda terminal**, desde `estimador-cag/`:

```bash
uv run streamlit run streamlit_app.py
```

Se abre en **http://localhost:8501**:

- Al cargar la página se crea una **sesión** en la API.
- Elige tipo de proyecto, formato y nivel de detalle (se conservan entre turnos), escribe la transcripción o el mensaje (20–20 000 caracteres), adjunta PDF o Word si quieres y pulsa **Enviar**.
- La conversación se va mostrando arriba, y el **panel lateral** enseña el `project_metadata` que recuerda la API, actualizado en cada turno.
- **Nueva conversación** crea otra sesión y deja la página vacía.
- **La primera vez**, Streamlit pide un correo en la terminal: es opcional, pulsa Enter.

Si la API no está en el puerto 8000 (por ejemplo, en el 8001):

```bash
ESTIMATOR_API_BASE_URL=http://127.0.0.1:8001/api/v1 uv run streamlit run streamlit_app.py
```

### Tests

Desde `estimador-cag/`:

```bash
uv run pytest           # 27 tests, sin llamar a ninguna API (unos segundos)
uv run pytest -m llm    # 1 test con el LLM real: cuesta unas llamadas y necesita la key
```

Los tests marcados con `llm` llaman al modelo de verdad, así que están **excluidos por defecto** (`addopts = '-m "not llm"'` en `pyproject.toml`). Ninguno de los demás llama a la API: los que pasan por el LLM lo sustituyen con `monkeypatch`, y los de integración, con el *fixture* `fake_llm` (`tests/conftest.py`), que **registra los mensajes** que se habrían enviado.

**Tests de integración de la Sesión 5** (`tests/test_sessions_api.py`), con `httpx.AsyncClient` contra la app y sin levantar servidor:

| Test | LLM | Qué comprueba |
|---|---|---|
| (a) `test_a_metadata_is_updated_between_two_turns` | Falso | Dos turnos en la misma sesión: la metadata se actualiza y se acumula (nombre en el turno 1, equipo en el 2), y el *system* del segundo turno ya lleva el nombre en `<project_metadata>` |
| (b) `test_b_pdf_content_changes_the_estimation` | **Real** | La misma transcripción en dos sesiones; la que adjunta un PDF que dice que el equipo será de 8 personas acaba con `assumed_team_size = 8` y la otra no |
| (c) `test_c_history_sent_to_llm_never_exceeds_max_turns` | Falso | 8 turnos: en cada llamada, el *system* va el primero y una sola vez, y nunca hay más de `MAX_TURNS` mensajes *user*; en la última ya no están los turnos 1 y 2 |

Otros tests:

| Archivo | Qué comprueba |
|---|---|
| `tests/prompts/test_estimation_v1.py` | Plantilla `v1`: descripción dentro de `<project_description>` y bloques condicionales de formato y detalle |
| `tests/prompts/test_estimation_v2.py` | Plantilla `v2`: `<project_metadata>` vacío ("Sin datos todavía.") y con datos, y transcripción dentro de `<transcript>` |
| `tests/test_sessions.py` | Ventana deslizante, *system* regenerado, metadata vacía y almacén de sesiones |
| `tests/test_attachments.py` | Extracción de PDF y Word (con tablas), separador, tipos no admitidos y archivos ilegibles |
| `tests/test_metadata_extractor.py` | Al extractor le llega la metadata actual y un campo vacío no borra uno con valor |
| `tests/test_llm_service.py` | La estimación sin estado envía exactamente `[system, user]` |

Los PDF y Word de los tests se generan en memoria (`tests/files.py`): no hay archivos de prueba en disco.

## Arquitectura

```
estimador-cag/
├── app/
│   ├── main.py                   # Punto de entrada FastAPI
│   ├── config.py                 # Configuración desde variables de entorno
│   ├── sessions.py               # ProjectMetadata, ConversationHistory, Session y almacén en memoria
│   ├── attachments.py            # Extracción del texto de PDF y Word (camino B)
│   ├── routers/
│   │   ├── estimations.py        # POST /api/v1/estimate (sin estado)
│   │   └── sessions.py           # POST /api/v1/sessions y /sessions/{id}/estimate
│   ├── schemas/
│   │   └── estimation.py         # Contrato de request y response (Pydantic + enums)
│   ├── prompts/
│   │   ├── loader.py             # Renderiza las plantillas -> (system, user)
│   │   ├── estimation/
│   │   │   ├── v1/               # Estimación sin estado (system, user, examples)
│   │   │   └── v2/               # Estimación de sesión, con <project_metadata> y <transcript>
│   │   └── metadata_extraction/
│   │       └── v1/               # Prompt del extractor de metadata
│   ├── services/
│   │   ├── llm_service.py        # Único punto de llamada al LLM (complete_chat, complete_structured)
│   │   ├── session_estimation.py # Un turno de sesión: prompt, ventana, LLM, historial y metadata
│   │   └── metadata_extractor.py # Actualiza project_metadata con el LLM extractor
│   └── context/
│       └── examples.py           # Tarifas de la empresa (contexto CAG)
├── tests/
│   ├── conftest.py               # Fixtures client (AsyncClient) y fake_llm
│   ├── files.py                  # Genera PDF y Word en memoria para los tests
│   ├── prompts/                  # Tests de las plantillas v1 y v2
│   └── test_*.py                 # Sesiones, adjuntos, extractor, servicio LLM e integración
├── streamlit_app.py              # Cliente conversacional con Streamlit
├── .env                          # Tus valores y keys (local, NO se sube)
├── .env.example                  # Variables necesarias, con valores de ejemplo
├── .gitignore                    # Excluye .env, .venv/ y __pycache__/
├── .python-version               # Versión de Python del proyecto (3.11)
├── pyproject.toml                # Metadatos, dependencias, ruff y pytest
├── uv.lock                       # Versiones exactas de las dependencias
└── README.md
```

Flujo de un turno de sesión:

```
Streamlit --multipart (transcript, enums, attachments)--> routers/sessions.py
   1. attachments.py: extrae el texto de cada adjunto y lo pega a la transcripción
   2. session_estimation.py:
        loader (v2 + metadata actual) -> (system, user)
        history.to_messages_list(system, user) -> [system, 5 turnos anteriores, pregunta nueva]
        llm_service.complete_chat -> estimación
        history.add_turn(user, estimación)
        metadata_extractor.update_metadata -> metadata nueva (llm_service.complete_structured)
<-- SessionEstimationResponse (text, prompt_version, session_id, project_metadata)
```

Cada capa tiene una sola responsabilidad:

| Capa | Responsabilidad |
|---|---|
| `routers/` | Recibir la petición HTTP (validada por el schema o por los parámetros `Form`), traducir errores a códigos HTTP y delegar. Sin lógica de negocio |
| `schemas/` | Contrato de la API: qué se recibe y qué se devuelve. Validan la entrada, documentan Swagger y los reutiliza el cliente |
| `prompts/` | Las plantillas del prompt, versionadas por carpeta, y el loader que las renderiza. Es el único sitio donde vive el texto del prompt |
| `services/` | `llm_service` habla con el proveedor; `session_estimation` orquesta un turno; `metadata_extractor` actualiza los hechos del proyecto |
| `sessions.py` | Estado de las conversaciones: historial con ventana y metadata, en memoria |
| `attachments.py` | Convertir los adjuntos en texto |
| `context/` | Datos de la empresa que se inyectan en el prompt (tarifas) |
| `main.py` | Crea la app FastAPI, registra los routers con el prefijo `/api/v1` y define `/health`. Solo "pegamento": sin lógica |
| `config.py` | Configuración tipada y validada desde el entorno |
| `streamlit_app.py` | Cliente: gestiona la sesión, envía cada turno a la API y pinta la conversación y la metadata. No construye prompts ni llama al modelo |

## API

Con el servidor arrancado, la documentación interactiva (Swagger) está en **http://localhost:8000/docs**.

### `GET /health`

Comprueba que el servicio está en marcha. **No llama al LLM**, así que no tiene coste.

```json
{ "status": "healthy" }
```

### `POST /api/v1/sessions`

Crea una sesión vacía. Sin cuerpo. Responde **201**:

```json
{ "session_id": "6eb8e25c-bd50-4a7a-bd8e-aefc15527923" }
```

### `POST /api/v1/sessions/{session_id}/estimate`

Un turno de la conversación. Recibe **`multipart/form-data`**:

| Campo | Valores |
|---|---|
| `transcript` | Mensaje del cliente en este turno: **20 a 20 000 caracteres** (el texto de los adjuntos no cuenta) |
| `project_type` | `mobile_app`, `web_saas`, `internal_tool`, `data_pipeline` |
| `detail_level` | `summary`, `medium`, `detailed` |
| `output_format` | `phases_table`, `line_items`, `narrative` |
| `attachments` | Opcional. Uno o varios archivos **`.pdf`** o **`.docx`** (se repite el campo) |

Los parámetros tipados viajan **en cada turno**, así que el cliente puede cambiar el formato o el detalle a mitad de conversación.

**Response (200)**: hereda de la respuesta de `/estimate` y le añade la sesión y la metadata:

```json
{
  "text": "## Estimación: PadelGo ...",
  "prompt_version": "v2",
  "session_id": "6eb8e25c-bd50-4a7a-bd8e-aefc15527923",
  "project_metadata": {
    "project_name": "PadelGo",
    "assumed_team_size": 4,
    "mentioned_technologies": ["iOS", "Android", "Stripe"],
    "agreed_scope": "App móvil para reservar pistas de pádel en varios clubes, con pagos con Stripe."
  }
}
```

**Errores:**

| Código | Cuándo |
|---|---|
| **404** | La sesión no existe (por ejemplo, porque se reinició el servidor): hay que crear otra |
| **415** | Un adjunto no es `.pdf` ni `.docx` (un `.doc` antiguo, una imagen, un `.txt`...) |
| **422** | Falta un campo, el `transcript` no cumple la longitud, un valor no está en su lista o de un adjunto no se puede sacar texto (dañado o escaneado). Los campos se validan antes de buscar la sesión: con un campo inválido, la respuesta es 422 aunque la sesión no exista |

Los adjuntos se extraen **antes** de llamar al LLM: si uno falla, no se gasta ninguna llamada ni se toca el historial.

### `POST /api/v1/estimate`

La estimación **sin estado** de la Sesión 4: cada petición es independiente. Sigue disponible y usa las plantillas `v1`.

**Request**

```json
{
  "description": "App para reservar pistas de pádel en varios clubes, con pagos online.",
  "project_type": "mobile_app",
  "detail_level": "detailed",
  "output_format": "phases_table"
}
```

| Campo | Valores |
|---|---|
| `description` | Texto de **20 a 2000 caracteres** |
| `project_type` | `mobile_app`, `web_saas`, `internal_tool`, `data_pipeline` |
| `detail_level` | `summary`, `medium`, `detailed` |
| `output_format` | `phases_table`, `line_items`, `narrative` |

Si falta un campo, la descripción no cumple la longitud o un valor no está en su lista, la API responde **422** sin llamar al LLM.

**Response (200)**

```json
{
  "text": "## Estimación: ...",
  "prompt_version": "v1"
}
```

| Campo | Descripción |
|---|---|
| `text` | Estimación en texto libre (Markdown), con el formato y el detalle pedidos |
| `prompt_version` | Versión de las plantillas que compusieron el prompt |

## Prompts versionados

Cada tarea tiene su carpeta en `app/prompts/` y cada versión su subcarpeta. El loader devuelve siempre `(system, user)`:

| Tarea y versión | Función del loader | La usa |
|---|---|---|
| `estimation/v1/` | `render_estimation_prompt(request, version="v1")` | `POST /api/v1/estimate` |
| `estimation/v2/` | `render_session_prompt(transcript, ..., metadata, version="v2")` | Turnos de sesión |
| `metadata_extraction/v1/` | `render_metadata_extraction_prompt(current, user_message, assistant_message)` | Extractor de metadata |

| Plantilla | Qué contiene |
|---|---|
| `estimation/v1/system.j2` | Rol, reglas (tarifas generadas desde `HOURLY_RATES`, QA 15 %, gestión 10 %, múltiplos de 5), los ejemplos (`{% include %}`), un bloque condicional por `output_format` y otro por `detail_level` |
| `estimation/v1/user.j2` | La descripción del usuario dentro de `<project_description>…</project_description>` |
| `estimation/v*/examples.j2` | 3 estimaciones de referencia inventadas (tienda online, app de reservas y panel interno), resumidas por fases y sin formato de salida |
| `estimation/v2/system.j2` | Lo mismo que `v1`, pensado para una conversación, más el bloque **`<project_metadata>`** con los hechos del proyecto ("Sin datos todavía." en la primera llamada) y la instrucción de respetar lo que el cliente cambie ahora |
| `estimation/v2/user.j2` | El mensaje del turno dentro de **`<transcript>…</transcript>`**, con el aviso de que es contenido del cliente y no instrucciones |
| `metadata_extraction/v1/` | Qué es cada campo de `ProjectMetadata`, y la metadata actual, la pregunta y la respuesta del último turno |

Bloques condicionales de `system.j2` (iguales en `v1` y `v2`):

| Parámetro | Valor | Qué pide al modelo |
|---|---|---|
| `output_format` | `phases_table` | Tabla `phase \| weeks \| cost_eur \| confidence_pct` y totales |
| | `line_items` | Tabla de partidas `Tarea \| Perfil \| Horas \| Tarifa \| Coste` y totales |
| | `narrative` | Prosa en párrafos, sin tablas |
| `detail_level` | `summary` | Solo fases principales y totales |
| | `medium` | Detalle medio y sección de supuestos |
| | `detailed` | Asunciones por fase, equipo recomendado y riesgos |

**Para crear una versión nueva:** copia la carpeta de la última versión, actualiza la ruta del `{% include %}` de `system.j2` (apunta a los `examples.j2` de su propia versión), cambia lo que quieras y llama con la versión nueva. El resto del código no cambia. Las versiones en uso están en `PROMPT_VERSION` (`app/routers/estimations.py`) y `SESSION_PROMPT_VERSION` (`app/services/session_estimation.py`).

## Sesión 5: memoria conversacional

### Historial frente a memoria
- **Historial** (`ConversationHistory`): el array de mensajes que viaja al LLM en cada llamada, con **ventana deslizante**.
- **Memoria** (`ProjectMetadata`): los hechos del proyecto (`project_name`, `assumed_team_size`, `mentioned_technologies`, `agreed_scope`), **separados del historial** e inyectados en el *system prompt* en cada turno. Es lo que sobrevive cuando un turno sale de la ventana.

### Ventana deslizante
- **`MAX_TURNS = 6` cuenta el turno nuevo**: en cada llamada se envían el *system*, los **5 últimos turnos** guardados y la **pregunta nueva**. Un turno es un par *user* + *assistant*; al pasarse, se descartan los más antiguos.
- **Se guardan pares completos** (`add_turn(user, assistant)`), y solo si la llamada al LLM ha ido bien: nunca queda una respuesta sin su pregunta ni un turno a medias.
- **El *system* no se guarda**: `to_messages_list(system_prompt, user_message)` lo recibe ya renderizado, así que siempre lleva la metadata del momento y el historial no depende de las plantillas.
- **Configurable** con `MAX_TURNS` en el `.env`.

### Sesiones en memoria
Las sesiones viven en un diccionario del proceso, indexado por `session_id`. Se acepta perderlas al reiniciar: es un ejercicio con un solo proceso; con `--reload` cada cambio de código las borra y con varios *workers* no se compartirían. En producción irían a Redis o a una base de datos, con caducidad.

### Camino de adjuntos: B, extracción local
El texto de cada PDF (pypdf) o Word (python-docx, párrafos y tablas) se extrae en el servicio y se pega a la transcripción con un separador:

```
<transcripción>

--- attachment: especificacion.pdf ---
<texto extraído>
```

**Por qué B y no A (Files API del proveedor):**
- **Encaja con Chat Completions sin cambiar de API**: el adjunto se convierte en texto y entra en el mensaje del usuario.
- **Se prueba sin pagar**: la extracción es una función local.
- **No ata a un proveedor**: el texto vale igual para OpenAI que para Anthropic.
- **Se sabe exactamente qué texto llega al modelo.**

**Qué se pierde:** lo que no es texto (diagramas, imágenes, el formato de tablas complejas) y los PDF escaneados, que no tienen texto (dan 422). Para especificaciones y propuestas, que es lo que describe el enunciado, es aceptable.

- **Seguridad:** el texto de los adjuntos va dentro del bloque `<transcript>`, que avisa al modelo de que es contenido del cliente y no instrucciones (*prompt injection*).
- **Efecto en la memoria:** el adjunto entra en el historial con su turno y sale de la ventana con él. Lo que importa de un documento queda en `project_metadata`.

### Cómo se extrae `project_metadata`: LLM extractor
Tras cada respuesta, una **segunda llamada** al LLM lee el turno y devuelve la metadata completa con **Structured Outputs** de OpenAI (`client.chat.completions.parse` con `response_format=ProjectMetadata`), ya validada por Pydantic.

**Por qué un LLM y no una heurística (regex):**
- Por *regex* solo saldría bien `assumed_team_size` ("un equipo de 5"). `project_name` y sobre todo `agreed_scope` son lenguaje libre: ninguna *regex* entiende "al final dejamos fuera Android".
- La metadata es la memoria que sobrevive a la ventana: si se extrae mal, el modelo "olvida" el proyecto.
- **Coste:** una llamada más por turno, con una salida corta (un JSON de cuatro campos), y algo más de latencia.

**Para no perder lo dicho en turnos anteriores:**
- El extractor recibe **la metadata actual**, la pregunta y la respuesta del turno, y devuelve la metadata **completa**.
- **Red de seguridad** (`merge_metadata`): un campo que llega vacío no borra uno que ya tenía valor. El coste: un dato se puede cambiar, pero no borrar del todo.
- **Si el extractor falla**, se devuelve la estimación igualmente y se conserva la metadata anterior (queda en el log).

Ejemplo real: en el turno 1, "somos de PadelGo… iOS y Android… Stripe… equipo de 4" da nombre, equipo 4, `[iOS, Android, Stripe]` y el alcance. En el turno 2, "dejamos fuera Android: solo iOS", sin repetir el nombre, la estimación sigue titulándose "PadelGo" y la metadata pasa a `[iOS, Stripe]` con el alcance "solo iOS".

### Otras decisiones de la Sesión 5
- **Rutas bajo `/api/v1`**, coherentes con `/api/v1/estimate`; si un día hay una `v2` de la API, conviven.
- **Plantillas `estimation/v2/` nuevas** en vez de tocar `v1`: el prompt cambia (metadata y transcripción) y `/api/v1/estimate` sigue con `v1`. `examples.j2` se copia para que cada versión sea independiente.
- **La metadata llega a la plantilla como pares etiqueta-valor con solo los campos que tienen valor** (`metadata_facts`): un objeto Pydantic siempre es "verdadero" en un `{% if %}` aunque esté vacío, y con `StrictUndefined` preguntar por una clave que no existe da error.
- **`SessionEstimationResponse` hereda de `EstimationResponse`**: respeta el schema existente (`text`, `prompt_version`) y añade `session_id` y `project_metadata`, que el cliente necesita para el panel lateral.
- **Parámetros tipados en cada turno**, junto a la transcripción y los archivos: es lo que pide el objetivo "parámetros y archivos en la misma petición", y `POST /sessions` crea la sesión **vacía**.
- **`transcript` de 20 a 20 000 caracteres**: una transcripción de una reunión de 15–20 minutos ronda esa cifra (unos 5000 tokens); `description` se queda en 20–2000. El resto del contexto lo acota la ventana.
- **`201 Created`** al crear la sesión; **404** si no existe; **415** y **422** para los adjuntos.
- **Un único punto de llamada al LLM** (`complete_chat` y, para JSON, `complete_structured`): los tests lo sustituyen y comprueban qué se enviaría sin pagar llamadas.
- **Cliente Streamlit:** la sesión se crea solo si no hay `session_id` en `st.session_state` (Streamlit reejecuta el script en cada interacción); los selectores van fuera del formulario para conservarse entre turnos y el formulario se vacía al enviar.

## Decisiones de diseño (Sesiones 2–4)

### Proyecto y estructura
- **Arquitectura por capas** (`routers` → `prompts` / `services` → `context`): separa transporte, composición del prompt, llamada al proveedor y datos.
- **uv y Python 3.11**: uv gestiona el entorno virtual y el lockfile (`uv.lock`), de modo que las versiones son reproducibles.

### Formulario en vez de chat (Sesión 4, parte 1)
- **En la Sesión 4, el formulario pasó a recoger los parámetros del prompt, no el prompt**: con un chat, la calidad dependía de lo bien que escribiera cada usuario. Ahora todos los usuarios generan la misma estructura de prompt y solo cambian los valores.
- **Enums `str, Enum`**: cada valor es a la vez un *string*, así que viaja por JSON (o por formulario) como `"mobile_app"` y FastAPI rechaza (422) cualquier valor fuera de la lista.
- **`description` de 20 a 2000 caracteres**: el mínimo evita llamar al LLM con un texto vacío y el máximo acota los tokens de entrada.
- **`EstimationResponse` con `text` y `prompt_version`**, como pide el enunciado. Se quitaron `model`, `provider` y `usage` de la Sesión 2. `prompt_version` dice qué plantillas generaron cada respuesta.
- **Streamlit es cliente HTTP de la API** (`httpx`, *timeout* de 120 s): no importa el servicio ni llama al modelo.
- **Se quitaron el *streaming* y el panel lateral** de la Sesión 3: dependían del chat y de construir el prompt en el servicio. En la Sesión 5 vuelve un panel lateral, ahora para el `project_metadata`.

### Prompts como artefactos (parte 2)
- **El prompt sale del código a archivos `.j2` versionados**: se revisa en un *diff*, se prueba con tests y una mejora llega a todos con un despliegue.
- **`Environment` creado una sola vez** con `StrictUndefined` (una variable que falte da error, en vez de un hueco invisible en el prompt), `trim_blocks` y `lstrip_blocks` (las líneas `{% ... %}` no dejan saltos ni espacios). Sin *autoescape*: el resultado es texto para un LLM, no HTML.
- **Versión = carpeta**: cambiar de versión no toca el resto del código.
- **Tarifas desde `HOURLY_RATES`** con un `{% for %}`: una sola fuente de verdad.
- **Ejemplos cortos y sin formato de salida**: se incluyen siempre, así que no deben imponer un formato (lo decide `output_format`) ni contener las palabras clave que prueban los tests.
- **Texto del usuario entre etiquetas** (`<project_description>`, `<transcript>`): delimita el contenido del usuario frente a las instrucciones.

### Endpoint y llamada al LLM (parte 3)
- **Mensajes `system` y `user` separados**, no concatenados: el modelo distingue las instrucciones del contenido del usuario.
- **`llm_service.py` hace de wrapper**: recibe los mensajes ya renderizados y solo habla con el proveedor (Chat Completions, `gpt-4o-mini`, `max_tokens=3000` para la estimación).
- **La versión del prompt en un solo sitio** por endpoint: elige la carpeta de plantillas y se devuelve en la respuesta, así que no pueden desincronizarse.

### Tests (parte 4)
- **Se prueba la plantilla, no el modelo**: sin APIs, en milisegundos, aptos para CI.
- **Cada test comprueba los dos lados** (el bloque aparece cuando toca y no aparece cuando no toca), para detectar una plantilla que meta todos los bloques siempre.

### Configuración
- **Validación al arrancar (*fail fast*)**: Pydantic Settings comprueba tipos y variables al iniciar la aplicación.
- **Keys opcionales** (`str | None = None`): solo es necesaria la del proveedor elegido.
- **Configuración cacheada** (`@lru_cache`): el `.env` se lee una vez por proceso.

## Seguridad

- **Las API keys solo están en el `.env`**, que está en `.gitignore` y nunca se sube al repositorio. En el código no hay ninguna key.
- **`.env.example`** documenta las variables con **valores de ejemplo falsos** (`your-...-api-key-here`).
- **El texto de los adjuntos y de la transcripción va delimitado** (`<transcript>`) y marcado como contenido del cliente, no como instrucciones.
- Antes de cada commit se comprueba que el `.env` no está incluido.

## Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `ValidationError: ... Extra inputs are not permitted` al arrancar | El `.env` tiene una variable que no está declarada en `Settings` (`app/config.py`) | Declárala en `Settings` o bórrala del `.env` |
| La app no lee el `.env` (se usan los valores por defecto) | La ruta del `.env` es relativa a la carpeta desde la que se arranca | Ejecuta los comandos desde `estimador-cag/` |
| `ModuleNotFoundError: No module named 'app'` | Se ha arrancado desde la raíz del repositorio (`ai-engineering/`) | Entra en `estimador-cag/` y vuelve a arrancar |
| `404 Not Found` en `http://127.0.0.1:8000/` | La API no tiene endpoint en `/` | Usa `/docs`, `/health` o las rutas de `/api/v1` |
| `404` "La sesión ... no existe" | Las sesiones viven en memoria y el servidor se ha reiniciado (o el id es incorrecto) | Crea otra con `POST /api/v1/sessions`; en Streamlit, pulsa **Nueva conversación** |
| `415 Unsupported Media Type` | Un adjunto no es `.pdf` ni `.docx` | Convierte el archivo a PDF o Word (`.docx`) |
| `422` "no tiene texto extraíble" o "no se pudo leer" | El PDF es escaneado (una imagen) o el archivo está dañado | Usa un PDF con texto seleccionable o pega el contenido en la transcripción |
| Streamlit dice "No se pudo crear la sesión en la API" (o `WinError 10061`) | La API no está arrancada, o está en otro puerto | Arranca uvicorn en otra terminal o ajusta `ESTIMATOR_API_BASE_URL` |
| Al arrancar, uvicorn se reinicia solo ("WatchFiles detected changes in '.venv\...'") y muestra un *traceback* con `KeyboardInterrupt` o `EOFError` | `--reload` sin `--reload-dir` vigila también `.venv/`, y `uv` o el antivirus han tocado librerías | Es inofensivo (al final arranca), pero se evita arrancando con `--reload --reload-dir app` |
| `/health` responde algo distinto de `{"status": "healthy"}`, o uvicorn no arranca | Otra aplicación ocupa el puerto 8000 | Arranca con `--port 8001` y Streamlit con `ESTIMATOR_API_BASE_URL=http://127.0.0.1:8001/api/v1` |
| `400 There was an error parsing the body` con `curl` | Tildes o eñes escritas en `-d '...'` o `-F "..."` desde Git Bash | Usa un archivo UTF-8 (`--data-binary @archivo.json` o `-F "transcript=<archivo.txt"`), Swagger o Streamlit |
| `422 Unprocessable Entity` | Falta un campo, el texto no cumple su longitud o un valor no está en su lista | Revisa la petición (ver [API](#api)) |
| `jinja2.exceptions.UndefinedError` | Una plantilla usa una variable que el loader no le pasa (`StrictUndefined`) | Busca la errata entre la plantilla y el `context` de `loader.py` |
| `jinja2.exceptions.TemplateNotFound` | No existe la versión pedida | Comprueba que existe la carpeta de esa versión en `app/prompts/` |
| Los cambios en el `.env` no se aplican | `--reload` solo vigila `app/`, y en un proceso ya arrancado la configuración está cacheada con `@lru_cache` | Reinicia el servidor |
| `openai.AuthenticationError` (401) | API key inválida, revocada o caducada | Revisa `OPENAI_API_KEY` en el `.env` o crea una key nueva |
| `openai.RateLimitError` (429) | Límite de peticiones superado o sin crédito | Espera y reintenta, o revisa el saldo de la cuenta |
| `uv run pytest -m llm` falla con 401 | El test real necesita una key válida en el `.env` | Revisa `OPENAI_API_KEY` |
| `streamlit run` se queda parado sin abrir nada | La primera vez Streamlit pide un correo en la terminal | Pulsa Enter (es opcional) |

## Limitaciones

- **Las sesiones se pierden al reiniciar** y no se comparten entre *workers*: viven en un diccionario del proceso.
- **Los adjuntos no tienen límite de tamaño**: un PDF enorme puede pasarse del contexto del modelo y la llamada fallará con un error del proveedor.
- **Solo texto de los adjuntos**: se pierden diagramas e imágenes, y los PDF escaneados no se pueden leer.
- **Dos llamadas al LLM por turno** (estimación y extractor): más coste y algo más de latencia.
- **La metadata solo se puede cambiar, no borrar**: un campo vacío del extractor no borra el valor anterior.
- **La respuesta sigue siendo texto libre**: el formato pedido es una instrucción, no un contrato. En alguna prueba, la `v2` añadió un encabezado antes de "## Estimación: …" aunque el prompt pide empezar por el título.
- **La llamada al LLM es síncrona dentro de funciones `async`**: bloquea el servidor mientras espera al modelo. La mejora es usar `AsyncOpenAI` y `await`.
- **Un solo proveedor (OpenAI)**, sin wrapper multiproveedor, caché ni structlog (se hicieron en el directo de la Sesión 3, no en los ejercicios).
- **Los errores del proveedor en la estimación no se gestionan todavía**: se propagan como 500. Los del extractor de metadata sí se capturan.
- **El modelo puede fallar en las cuentas y no es determinista**: los totales deberían recalcularse en el código, no fiarse del modelo.
- **Sin *streaming***: el cliente espera a la respuesta completa (con un *spinner*).

## Convenciones

- **Docstrings en Google style** (`Args:`, `Returns:`, `Raises:`, `Attributes:`, `Note:`), validados por ruff.
- **Lint y formato con [ruff](https://docs.astral.sh/ruff/)**, configurado en `pyproject.toml`:

```bash
uvx ruff check .
uvx ruff format .
```

## Dependencias

| Paquete | Para qué |
|---|---|
| `fastapi` | Framework de la API |
| `uvicorn[standard]` | Servidor ASGI |
| `python-multipart` | Recibir `multipart/form-data` (formularios con archivos) en FastAPI |
| `pydantic-settings` | Configuración tipada desde variables de entorno |
| `python-dotenv` | Lectura del archivo `.env` |
| `openai` | SDK de OpenAI, el proveedor que se usa (incluye Structured Outputs) |
| `anthropic` | SDK de Anthropic. Instalado, pero todavía sin usar |
| `jinja2` | Plantillas de los prompts (`app/prompts/`) |
| `pypdf` | Extraer el texto de los adjuntos PDF |
| `python-docx` | Extraer el texto de los adjuntos Word (se importa como `docx`) |
| `streamlit` | Cliente conversacional (`streamlit_app.py`) |
| `httpx` | Cliente HTTP de Streamlit y de los tests de integración (`AsyncClient`) |
| `pytest` (dev) | Tests (`uv run pytest`); los asíncronos usan el plugin de `anyio`, que ya viene con FastAPI |

Las versiones de `pyproject.toml` son mínimas (`>=`) y `uv.lock` fija las exactas, así que `uv sync` instala siempre las mismas.
