# Estimador CAG

Servicio **FastAPI** que recibe la **descripción de un proyecto de software** con unos parámetros tipados (tipo de proyecto, nivel de detalle y formato de salida) y devuelve una **estimación** generada por un LLM. Incluye un **formulario con Streamlit** que llama a la API.

El prompt no lo escribe el usuario: lo compone el servicio con **plantillas Jinja2 versionadas** (`app/prompts/estimation/v1/`). Usa arquitectura **CAG (Cache Augmented Generation)**: unas pocas estimaciones de referencia y las tarifas de la empresa se inyectan directamente en el prompt de cada llamada. No hay base de datos, ni *retrieval*, ni persistencia.

> Proyecto 1 del Máster AI Engineering (LIDR). Sesión 2: *Scaffolding del proyecto FastAPI*. Sesión 3: *Wrapper de interfaz conversacional* (Streamlit). Sesión 4: *Del chat a la interfaz de producto*. Este README crece con cada ejercicio.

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
| 1 | Schemas Pydantic (`EstimationRequest` con enums, `EstimationResponse`) y formulario `st.form` que hace POST a la API | ✅ |
| 2 | Plantillas Jinja2 `v1/` (`system.j2`, `user.j2`, `examples.j2`) y `loader.py` | ✅ |
| 3 | Endpoint con mensajes `system` y `user` separados y `prompt_version` en la respuesta | ✅ |
| 4 | 3 tests de la plantilla (`tests/prompts/test_estimation_v1.py`) | ✅ |
| Bonus | `v2/`, `reference_projects` y log del prompt con structlog | No hechos (opcionales) |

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
| `OPENAI_API_KEY` | API key de OpenAI | — (necesaria si `LLM_PROVIDER=openai`) |
| `ANTHROPIC_API_KEY` | API key de Anthropic | — (necesaria si `LLM_PROVIDER=anthropic`) |
| `LLM_PROVIDER` | Proveedor: `openai` o `anthropic` | `openai` |
| `LLM_MODEL` | Modelo, p. ej. `gpt-4o-mini` o `claude-haiku-4-5` | `gpt-4o-mini` |
| `APP_ENV` | Entorno de ejecución | `development` |
| `LOG_LEVEL` | Nivel de logging | `DEBUG` |

La configuración se carga con Pydantic Settings (`app/config.py`) y se lee **una sola vez**, gracias a `@lru_cache`. **Si cambias el `.env`, reinicia el servidor**, porque `--reload` no lo vuelve a leer.

El formulario usa además la variable de entorno opcional `ESTIMATOR_API_URL` (por defecto `http://localhost:8000/api/v1/estimate`), por si la API corre en otro puerto o máquina.

#### Comprobar la configuración

Antes de arrancar el servidor, puedes comprobar que el `.env` se carga bien. Este comando **no muestra las keys**, solo si hay alguna:

```bash
uv run python -c "from app.config import get_settings; s = get_settings(); print(s.LLM_PROVIDER, s.LLM_MODEL, s.APP_ENV, s.LOG_LEVEL, bool(s.OPENAI_API_KEY or s.ANTHROPIC_API_KEY))"
```

Salida esperada con los valores por defecto y una key configurada:

```
openai gpt-4o-mini development DEBUG True
```

Si sale un `ValidationError`, consulta [Problemas frecuentes](#problemas-frecuentes).

### Arrancar la API

Desde la carpeta `estimador-cag/`, **no desde la raíz del repositorio**:

```bash
uv run uvicorn app.main:app --reload --reload-dir app
```

`--reload` reinicia el servidor cuando cambia el código, y `--reload-dir app` limita esa vigilancia a `app/`. Sin ella, uvicorn vigila también `.venv/` y puede reiniciarse solo cuando `uv` o el antivirus tocan las librerías (ver [Problemas frecuentes](#problemas-frecuentes)).

Cuando aparezca `Application startup complete.`, el servicio está en `http://127.0.0.1:8000`:

| URL | Qué hace |
|---|---|
| http://127.0.0.1:8000/health | Comprueba que responde: `{"status": "healthy"}` |
| http://127.0.0.1:8000/docs | Swagger: probar `POST /api/v1/estimate` con **Try it out** |
| http://127.0.0.1:8000/redoc | Documentación en formato ReDoc |

Prueba con `curl` (bash o Git Bash):

```bash
curl -X POST http://127.0.0.1:8000/api/v1/estimate \
  -H "Content-Type: application/json" \
  -d '{"description": "Landing page con formulario de contacto, blog con editor WYSIWYG y conexion con HubSpot. El cliente ya tiene el Figma; plazo ideal de 4 semanas.", "project_type": "web_saas", "detail_level": "medium", "output_format": "phases_table"}'
```

> En **PowerShell** este `curl` no funciona tal cual (las `\` y las comillas son de bash). En Windows lo más cómodo es Swagger (`/docs`) o Git Bash.
>
> En Git Bash, **no escribas tildes ni eñes dentro de `-d '...'`**: se envían con otra codificación y la API responde `400 There was an error parsing the body`. Si las necesitas, guarda el JSON en un archivo UTF-8 y usa `--data-binary @archivo.json`. Swagger y el formulario no tienen este problema.

### Formulario (Streamlit)

El formulario **llama a la API**, así que necesita el servidor FastAPI arrancado. En una **segunda terminal**, desde `estimador-cag/`:

```bash
uv run streamlit run streamlit_app.py
```

Se abre en **http://localhost:8501**. Escribe la descripción del proyecto (20–2000 caracteres), elige tipo, nivel de detalle y formato y pulsa **Generar estimación**. Debajo aparece la estimación y la versión del prompt que la generó. Para pararlo, `Ctrl+C` en la terminal.

- **La primera vez**, Streamlit pide un correo en la terminal: es opcional, pulsa Enter.

### Tests

Desde `estimador-cag/`:

```bash
uv run pytest
```

Son **tests de la plantilla, no del modelo**: renderizan el prompt y comprueban su contenido, sin llamar a ninguna API (tardan menos de un segundo).

| Test | Qué comprueba |
|---|---|
| `test_user_prompt_wraps_description_in_project_description_block` | La descripción aparece literal dentro de `<project_description>` |
| `test_phases_table_format_is_only_in_system_when_requested` | Con `phases_table` el *system* pide `confidence_pct`; con `narrative`, no |
| `test_detailed_level_asks_for_assumptions_per_phase` | Con `detailed` se piden asunciones por fase; con `summary`, no |

## Arquitectura

```
estimador-cag/
├── app/
│   ├── main.py              # Punto de entrada FastAPI
│   ├── config.py            # Configuración desde variables de entorno
│   ├── routers/
│   │   └── estimations.py   # Endpoint HTTP (capa de transporte)
│   ├── schemas/
│   │   └── estimation.py    # Contrato de request y response (Pydantic + enums)
│   ├── prompts/
│   │   ├── loader.py        # render_estimation_prompt(request, version) -> (system, user)
│   │   └── estimation/
│   │       └── v1/          # Plantillas versionadas del prompt
│   │           ├── system.j2
│   │           ├── user.j2
│   │           └── examples.j2
│   ├── services/
│   │   └── llm_service.py   # Llamada al LLM (hace de wrapper del proveedor)
│   └── context/
│       └── examples.py      # Tarifas de la empresa (contexto CAG)
├── tests/
│   └── prompts/
│       └── test_estimation_v1.py  # Tests de la plantilla v1
├── streamlit_app.py         # Formulario con Streamlit (cliente de la API)
├── .env                     # Tus valores y keys (local, NO se sube)
├── .env.example             # Variables necesarias, con valores de ejemplo
├── .gitignore               # Excluye .env, .venv/ y __pycache__/
├── .python-version          # Versión de Python del proyecto (3.11)
├── pyproject.toml           # Metadatos, dependencias y configuración de ruff
├── uv.lock                  # Versiones exactas de las dependencias
└── README.md
```

Flujo de una estimación:

```
Formulario (Streamlit) --POST EstimationRequest--> Router --> loader (plantillas v1) --(system, user)--> llm_service --> LLM
                       <--EstimationResponse------        <-- texto ----------------------------------
```

Cada capa tiene una sola responsabilidad:

| Capa | Responsabilidad |
|---|---|
| `routers/` | Recibir la petición HTTP (validada por el schema), pedir el prompt al loader, delegar la llamada en el servicio y devolver la respuesta |
| `schemas/` | Contrato de la API: qué se recibe y qué se devuelve. Validan la entrada, documentan Swagger y los reutiliza el formulario |
| `prompts/` | Las plantillas del prompt, versionadas por carpeta, y el loader que las renderiza. Es el único sitio donde vive el texto del prompt |
| `services/` | Hablar con el proveedor: recibe los mensajes ya renderizados y devuelve el texto |
| `context/` | Datos de la empresa que se inyectan en el prompt (tarifas) |
| `main.py` | Crea la app FastAPI, registra los routers con el prefijo `/api/v1` y define `/health`. Solo "pegamento": sin lógica |
| `config.py` | Configuración tipada y validada desde el entorno |
| `streamlit_app.py` | Formulario: recoge los parámetros, valida con `EstimationRequest`, hace POST a la API y pinta la respuesta. No construye prompts ni llama al modelo |

## API

Con el servidor arrancado, la documentación interactiva (Swagger) está en **http://localhost:8000/docs**.

### `GET /health`

Comprueba que el servicio está en marcha. **No llama al LLM**, así que no tiene coste.

```json
{ "status": "healthy" }
```

### `POST /api/v1/estimate`

Recibe los parámetros del formulario y devuelve la estimación.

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

Cada tarea tiene su carpeta en `app/prompts/` y cada versión su subcarpeta (`estimation/v1/`). `render_estimation_prompt(request, version="v1")` devuelve `(system, user)`.

| Plantilla | Qué contiene |
|---|---|
| `system.j2` | Rol, reglas (tarifas generadas desde `HOURLY_RATES`, QA 15 %, gestión 10 %, múltiplos de 5), los ejemplos (`{% include %}`), un bloque condicional por `output_format` y otro por `detail_level` |
| `user.j2` | La descripción del usuario dentro de `<project_description>…</project_description>` |
| `examples.j2` | 3 estimaciones de referencia inventadas (tienda online, app de reservas y panel interno), resumidas por fases y sin formato de salida |

Bloques condicionales de `system.j2`:

| Parámetro | Valor | Qué pide al modelo |
|---|---|---|
| `output_format` | `phases_table` | Tabla `phase \| weeks \| cost_eur \| confidence_pct` y totales |
| | `line_items` | Tabla de partidas `Tarea \| Perfil \| Horas \| Tarifa \| Coste` y totales |
| | `narrative` | Prosa en párrafos, sin tablas |
| `detail_level` | `summary` | Solo fases principales y totales |
| | `medium` | Detalle medio y sección de supuestos |
| | `detailed` | Asunciones por fase, equipo recomendado y riesgos |

**Para crear una versión nueva:** copia `v1/` como `v2/`, cambia lo que quieras y llama con `version="v2"`. El resto del código no cambia. La versión que usa el endpoint está en `PROMPT_VERSION` (`app/routers/estimations.py`).

## Decisiones de diseño

### Proyecto y estructura
- **Arquitectura por capas** (`routers` → `prompts` / `services` → `context`): separa transporte, composición del prompt, llamada al proveedor y datos.
- **uv y Python 3.11**: uv gestiona el entorno virtual y el lockfile (`uv.lock`), de modo que las versiones son reproducibles.

### Formulario en vez de chat (Sesión 4, parte 1)
- **El formulario recoge los parámetros del prompt, no el prompt**: con un chat, la calidad dependía de lo bien que escribiera cada usuario. Ahora todos los usuarios generan la misma estructura de prompt y solo cambian los valores.
- **Enums `str, Enum`**: cada valor es a la vez un *string*, así que viaja por JSON como `"mobile_app"` y FastAPI rechaza (422) cualquier valor fuera de la lista.
- **`description` de 20 a 2000 caracteres**: el mínimo evita llamar al LLM con un texto vacío y el máximo acota los tokens de entrada.
- **`EstimationResponse` con `text` y `prompt_version`**, como pide el enunciado. Se quitaron `model`, `provider` y `usage` de la Sesión 2. `prompt_version` dice qué plantillas generaron cada respuesta.
- **El cliente valida con el mismo schema** antes de enviar (`EstimationRequest`) y al recibir (`EstimationResponse`), y serializa con `model_dump(mode="json")` para que los enums viajen como su valor.
- **Streamlit pasa a ser cliente HTTP de la API** (`httpx`, *timeout* de 120 s), como pide el enunciado. Ya no importa el servicio ni llama al modelo.
- **Se quitan el *streaming* y el panel lateral** de la Sesión 3: dependían del chat y de construir el prompt en el servicio. La respuesta sigue siendo texto libre; la salida estructurada se trabaja en el directo.

### Prompts como artefactos (parte 2)
- **El prompt sale del código a archivos `.j2` versionados**: se revisa en un *diff*, se prueba con tests y una mejora llega a todos con un despliegue.
- **`Environment` creado una sola vez** con `StrictUndefined` (una variable que falte da error, en vez de un hueco invisible en el prompt), `trim_blocks` y `lstrip_blocks` (las líneas `{% ... %}` no dejan saltos ni espacios). Sin *autoescape*: el resultado es texto para un LLM, no HTML.
- **Versión = carpeta**: cambiar de versión no toca el resto del código.
- **Tarifas desde `HOURLY_RATES`** con un `{% for %}`: una sola fuente de verdad.
- **Ejemplos cortos y sin formato de salida**: se incluyen siempre, así que no deben imponer un formato (lo decide `output_format`) ni contener las palabras clave que prueban los tests.
- **Descripción entre etiquetas `<project_description>`**: delimita el texto del usuario frente a las instrucciones.

### Endpoint y llamada al LLM (parte 3)
- **Mensajes `system` y `user` separados**, no concatenados: el modelo distingue las instrucciones del contenido del usuario.
- **`llm_service.py` hace de wrapper**: recibe los mensajes ya renderizados y solo habla con el proveedor. La llamada es la misma de la Sesión 2 (Chat Completions, `gpt-4o-mini`, `max_tokens=3000`).
- **`PROMPT_VERSION` en un solo sitio**: elige la carpeta de plantillas y se devuelve en la respuesta, así que no pueden desincronizarse.

### Tests (parte 4)
- **Se prueba la plantilla, no el modelo**: sin APIs, en milisegundos, aptos para CI.
- **Cada test comprueba los dos lados** (el bloque aparece cuando toca y no aparece cuando no toca), para detectar una plantilla que meta todos los bloques siempre.
- **Lo que no cubren**: si el modelo sigue las instrucciones o si la estimación es buena. Eso necesita evaluar respuestas del modelo.

### Configuración
- **Validación al arrancar (*fail fast*)**: Pydantic Settings comprueba tipos y variables al iniciar la aplicación.
- **Keys opcionales** (`str | None = None`): solo es necesaria la del proveedor elegido.
- **Configuración cacheada** (`@lru_cache`): el `.env` se lee una vez.

## Seguridad

- **Las API keys solo están en el `.env`**, que está en `.gitignore` y nunca se sube al repositorio. En el código no hay ninguna key.
- **`.env.example`** documenta las variables con **valores de ejemplo falsos** (`your-...-api-key-here`).
- Antes de cada commit se comprueba que el `.env` no está incluido.

## Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `ValidationError: ... Extra inputs are not permitted` al arrancar | El `.env` tiene una variable que no está declarada en `Settings` (`app/config.py`) | Declárala en `Settings` o bórrala del `.env` |
| La app no lee el `.env` (se usan los valores por defecto) | La ruta del `.env` es relativa a la carpeta desde la que se arranca | Ejecuta los comandos desde `estimador-cag/` |
| `ModuleNotFoundError: No module named 'app'` | Se ha arrancado desde la raíz del repositorio (`ai-engineering/`) | Entra en `estimador-cag/` y vuelve a arrancar |
| `404 Not Found` en `http://127.0.0.1:8000/` | La API no tiene endpoint en `/` | Usa `/docs`, `/health` o `/api/v1/estimate` |
| El formulario dice "No se pudo obtener la estimación: ... connection" (o `WinError 10061`) | La API no está arrancada | Arranca uvicorn en otra terminal |
| Al arrancar, uvicorn se reinicia solo ("WatchFiles detected changes in '.venv\...'") y muestra un *traceback* con `KeyboardInterrupt` o `EOFError` | `--reload` sin `--reload-dir` vigila también `.venv/`, y `uv` o el antivirus han tocado librerías | Es inofensivo (al final arranca), pero se evita arrancando con `--reload --reload-dir app` |
| `/health` responde algo distinto de `{"status": "healthy"}`, o uvicorn no arranca | Otra aplicación ocupa el puerto 8000 | Arranca con `--port 8001` y el formulario con `ESTIMATOR_API_URL=http://127.0.0.1:8001/api/v1/estimate` |
| `400 There was an error parsing the body` con `curl` | Tildes o eñes escritas en `-d '...'` desde Git Bash | Usa un archivo UTF-8 con `--data-binary @archivo.json`, Swagger o el formulario |
| `422 Unprocessable Entity` | Falta un campo, la descripción no tiene 20–2000 caracteres o un valor no está en su lista | Revisa el cuerpo de la petición (ver [API](#api)) |
| `jinja2.exceptions.UndefinedError` | Una plantilla usa una variable que el loader no le pasa (`StrictUndefined`) | Busca la errata entre la plantilla y el `context` de `loader.py` |
| `jinja2.exceptions.TemplateNotFound` | No existe la versión pedida | Comprueba que existe `app/prompts/estimation/<versión>/` |
| Los cambios en el `.env` no se aplican | La configuración está cacheada con `@lru_cache` | Reinicia el servidor; `--reload` no basta |
| `openai.AuthenticationError` (401) | API key inválida, revocada o caducada | Revisa `OPENAI_API_KEY` en el `.env` o crea una key nueva |
| `openai.RateLimitError` (429) | Límite de peticiones superado o sin crédito | Espera y reintenta, o revisa el saldo de la cuenta |
| `streamlit run` se queda parado sin abrir nada | La primera vez Streamlit pide un correo en la terminal | Pulsa Enter (es opcional) |

## Limitaciones

- **La respuesta sigue siendo texto libre**: el formato pedido es una instrucción, no un contrato. Forzar JSON con *schema* queda para el directo de la Sesión 4.
- **La llamada al LLM es síncrona dentro de una función `async`**: bloquea el servidor mientras espera al modelo. La mejora es usar `AsyncOpenAI` y `await`.
- **Un solo proveedor (OpenAI)**, sin wrapper multiproveedor, caché ni structlog (se hicieron en el directo de la Sesión 3, no en los ejercicios).
- **Los errores de la API no se gestionan todavía**: se propagan a quien llama.
- **El modelo puede fallar en las cuentas y no es determinista**: los totales deberían recalcularse en el código, no fiarse del modelo.
- **Sin *streaming***: el formulario espera a la respuesta completa (con un *spinner*).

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
| `pydantic-settings` | Configuración tipada desde variables de entorno |
| `python-dotenv` | Lectura del archivo `.env` |
| `openai` | SDK de OpenAI, el proveedor que se usa |
| `anthropic` | SDK de Anthropic. Instalado, pero todavía sin usar |
| `jinja2` | Plantillas de los prompts (`app/prompts/`) |
| `streamlit` | Formulario (`streamlit_app.py`) |
| `httpx` | Cliente HTTP del formulario para llamar a la API |
| `pytest` (dev) | Tests (`uv run pytest`) |

Las versiones de `pyproject.toml` son mínimas (`>=`) y `uv.lock` fija las exactas, así que `uv sync` instala siempre las mismas.
