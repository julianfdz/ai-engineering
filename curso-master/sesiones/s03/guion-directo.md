# Sesión 3 — Guion del directo · Wrappers de modelos

> **Nota local (Julián).** Guion oficial de LIDR copiado tal cual del Notion de la edición 2026-09. En este PC la rama
> `session_3_live` va en el worktree `ai-engineering-s03` (rama local `session_03_live_local`) y se levanta con
> `docker compose -p aieng-s03live`. Diferencias reales con este guion: `contexto-sesion-03.md`.

# session-3-guide


# Sesión 3 — Guion en vivo

> **Proyecto:** `estimator/`**Branch de inicio:** `session_3` (sobre `session_2` ya integrado)
**Objetivo:** convertir el servicio CAG monoproveedor de la Sesión 2 en un servicio “production-grade”: abstracción de proveedor con fallback (LiteLLM), caché exact-match (Redis), streaming SSE y un cliente real (Streamlit). Todo se construye **encima** de la Sesión 2 sin romper sus knobs ni su validación estructural.

## Quickstart — arrancar todo y probar

> Bloque para tener delante mientras se da la sesión. Tres terminales abiertas en `/Users/antonioperez/projects/ia/ai-engineering/estimator`.

### Pre-requisito (una sola vez)

```bash
# Si uv no está instalado en el sistema:
brew install uv

# Crear .venv e instalar todas las deps (litellm, redis, sse-starlette, streamlit, …)
cd /Users/antonioperez/projects/ia/ai-engineering/estimator
uv sync
```

### Terminal 1 — Backend + Redis (Docker)

```bash
cd /Users/antonioperez/projects/ia/ai-engineering/estimator
docker compose up --build
# Esperar el log "Application startup complete"
```
API disponible en `http://localhost:8000`. Swagger en `/docs`. Demo SSE en `/static/sse_demo.html`.


### Terminal 2 — Streamlit (cliente HTTP, fuera de Docker)

```bash
cd /Users/antonioperez/projects/ia/ai-engineering/estimator
uv run streamlit run streamlit_app.py
# Abre http://localhost:8501
```

### Terminal 3 — Verificación rápida

```bash
cd /Users/antonioperez/projects/ia/ai-engineering/estimator

# Health
curl -s localhost:8000/health | jq
docker compose exec redis redis-cli ping     # → PONG

# Tests
uv run pytest -q                             # → 34 passed

# Cache miss → cache hit
TRANS=$(jq -Rs . < app/fixtures/long_transcription.txt)
curl -s localhost:8000/api/v1/estimate -H 'Content-Type: application/json' \
  -d "{\"transcription\":$TRANS}" | jq '{cache_hit, cost_usd, latency_ms}'
curl -s localhost:8000/api/v1/estimate -H 'Content-Type: application/json' \
  -d "{\"transcription\":$TRANS}" | jq '{cache_hit, cost_usd, latency_ms}'

# Stream SSE
curl -N -X POST localhost:8000/api/v1/estimate/stream \
  -H 'Content-Type: application/json' -d "{\"transcription\":$TRANS}"

# Inspeccionar Redis
docker compose exec redis redis-cli KEYS 'estimation:*'
```

### Parar todo

```bash
# En la terminal del backend: Ctrl+C, después
docker compose down            # detiene contenedores, conserva volúmenes
docker compose down -v         # ...y borra el volumen redis_data si quieres limpiar caché
# En la terminal de Streamlit: Ctrl+C
```

---


## Agenda y tiempos

| # | Bloque | Tiempo |
|---|---|---|
| 0 | Preparativos | pre-sesión |
| 1 | **Feedback del ejercicio previo: Streamlit** | **10 min** |
| 2 | Por qué necesitamos esta capa | 10 min |
| 3 | Settings y dependencias | 8 min |
| 4 | La capa de caché | 13 min |
| 5 | El LLMWrapper con LiteLLM | 22 min |
| — | **☕ Break** | **10 min** |
| 6 | Endpoint SSE | 13 min |
| 7 | Streamlit como cliente real | 8 min |
| 8 | Logging estructurado y observabilidad | 5 min |
| 9 | Demos cara a cara | 12 min |
| 10 | Tests | 4 min |
| 11 | Checklist de cierre | ≤5 min |
|  | **Total** | **~120 min** |
> **Punto de break (~min 63):** lo colocamos **después del Bloque 5** (LLMWrapper). Es la sección con mayor carga conceptual — Router, fallback, primitivas, refactor de `llm_service.py`. Después del café entramos en la parte demo-heavy (SSE, Streamlit, logs en vivo, fallback en directo), que es más rápida de seguir y mantiene la energía hasta el final.

---


## Bloque 0 — Preparativos (antes de empezar la sesión)

| Tarea | Comando |
|---|---|
| Confirmar branch | `git checkout session_3` |
| Limpiar entorno | `cd estimator && rm -rf .venv` |
| Instalar deps nuevas | `uv sync` |
| Levantar Redis (sin la app) | `docker compose up -d redis` |
| Verificar Redis | `docker compose exec redis redis-cli ping` → `PONG` |
| Comprobar que la suite verde pasa antes de tocar nada | `uv run pytest -q` |
**Variables nuevas que vamos a tocar** (`estimator/.env` y `.env.example`):

```plain text
PRIMARY_MODEL=gpt-4o-mini
FALLBACK_MODEL=claude-haiku-4-5-20251001
LLM_TIMEOUT=30
LLM_RETRIES=2
REDIS_URL=redis://localhost:6379    # docker-compose lo sobreescribe a redis://redis:6379
CACHE_TTL=86400
ESTIMATOR_API_BASE_URL=http://localhost:8000
```
⚠️ **Recordatorio Sesión 2:** `get_settings()` está cacheado con `@lru_cache`, así que cualquier cambio en `.env` requiere **reiniciar uvicorn por completo** (no basta `--reload`).


---


## Bloque 1 — Feedback del ejercicio previo: Streamlit (10 min)

> **Objetivo del bloque:** revisar cómo abordasteis el ejercicio de Streamlit (3 niveles), recoger preguntas y usar las decisiones que tomasteis como rampa hacia la arquitectura de hoy.

### 1.1 — Manos arriba (2 min)

Encuesta rápida en clase:

- **Nivel 1 — Chat básico** (`st.chat_message` + `st.chat_input` + historial en `st.session_state`): ¿quién lo tiene funcionando?
- **Nivel 2 — Streaming** (`st.write_stream` o placeholder con deltas): ¿quién consigue ver la estimación “escribiéndose”?
- **Nivel 3 — Sidebar con CAG y métricas** (system prompt, ejemplos, modelo, tokens, latencia): ¿quién llegó hasta aquí?
Tomad nota de quién está en cada nivel: en los demos de hoy vamos a ver cómo el endpoint nuevo cubre los Niveles 2 y 3 “gratis” desde el backend.


### 1.2 — La pregunta clave (3 min)

> ¿Cómo invocasteis al LLM desde `streamlit_app.py`?
Tres respuestas habituales — coged la vuestra:

|  | Cómo lo hicisteis | Lo que ocurre |
|---|---|---|
| **A** | `from app.services.llm_service import generate_estimation` y llamada en proceso | Streamlit y FastAPI comparten código pero son **dos procesos**. El `.env`, el cliente HTTP, las dependencias y la inicialización del LLM viven duplicadas. |
| **B** | `requests`/`httpx` contra `http://localhost:8000/api/v1/estimate` | Streamlit es un **cliente HTTP**. La lógica del LLM vive en UN único sitio (FastAPI). Es el patrón que vamos a consolidar hoy. |
| **C** | `from openai import OpenAI` o `from anthropic import Anthropic` directamente en `streamlit_app.py` | Tienes un **segundo backend escondido**. System prompt, ejemplos CAG, pricing y manejo de errores están duplicados. Cualquier ajuste tienes que hacerlo en dos sitios — y siempre se te olvidará uno. |
**No hay “respuesta correcta absoluta”**, pero sí una para nuestro contexto: **B**. Hoy lo justificamos arquitectónicamente.


### 1.3 — Trampas comunes que habréis visto (3 min)

- **API key hardcodeada o en **`**st.secrets**`** con la misma clave que el backend**: el ejercicio pide `.env` o `st.secrets`. Si elegiste la opción A o C, el ejercicio te obliga a tener la key en dos sitios — síntoma de que la arquitectura está pidiendo un cambio.
- **Streaming “falso”**: si la respuesta llega de golpe pero la pintáis con un `for char in text: placeholder.write(char)`, eso **no** es streaming — es animación cosmética. Streaming real implica que el primer byte sale del LLM mucho antes de que la respuesta esté completa.
- **System prompt diferente en Streamlit vs el endpoint**: muy frecuente con la opción C. La estimación que ve el alumno en el navegador es distinta a la que ve un consumidor de la API. Bug invisible.
- `**st.session_state.messages**`** perdido tras un rerun**: olvidar el bloque `if "messages" not in st.session_state` provoca que el historial se borre con cada interacción.

### 1.4 — Por qué este ejercicio era el “gancho” perfecto (2 min)

El ejercicio os ha forzado a tocar piezas que hoy vamos a mover de sitio:

| Necesidad del ejercicio | Dónde la pondremos hoy |
|---|---|
| “Reutiliza el system prompt del CAG” | El backend (LLMWrapper) — Streamlit no lo verá nunca |
| “La respuesta debe streamear” | Endpoint nuevo `POST /api/v1/estimate/stream` (SSE) |
| “Sidebar con tokens, modelo y latencia” | Cabeceras + JSON del endpoint, no cálculo del cliente |
| “API key fuera del código” | Sólo el backend la conoce. Streamlit ya no necesita keys de LLM |
> **Mensaje para los asistentes:** “El `streamlit_app.py` que escribisteis no se tira a la basura. Lo vamos a *adelgazar*: hoy quitará la importación del SDK del LLM, quitará el system prompt y se quedará con un único POST a un endpoint vuestro. Veréis que pasa de 80-100 líneas a ~50 y gana features que antes ni pensábais tener (caché, fallback, observabilidad).”

### 1.5 — Q&A rápido (≤2 min reservados)

Espacio para preguntas concretas del ejercicio. Si surgen dudas técnicas profundas, anotadlas y las atacamos cuando aparezca el bloque correspondiente (caché → Bloque 4, SSE → Bloque 6, Streamlit → Bloque 7).


---


## Bloque 2 — Por qué necesitamos esta capa (10 min)

**Problema 1 — Fragilidad mono-proveedor.** En Sesión 2 hablamos directamente con el SDK de OpenAI o Anthropic en `app/services/llm_service.py`. Si el proveedor cae (o tu key se queda sin saldo), el endpoint devuelve 500. No hay plan B.

**Problema 2 — Pago repetido.** Si dos clientes mandan la misma transcripción, pagamos dos veces. En un servicio real el coste se va por el techo.

**Problema 3 — UX percibida.** Una estimación tarda 8-15 segundos. Si el usuario ve un spinner mudo, parece roto.

**Solución arquitectónica:**


### [Slide 1 - Arquitectura del wrapper]

```plain text
[cliente] → [FastAPI] → [LLMWrapper] → [LiteLLM Router (primary | fallback)]
                              ↓
                       [EstimationCache (Redis)]
```
Una sola capa nueva (`LLMWrapper`) que **el resto del código no necesita conocer**: `generate_estimation()` sigue orquestando como en Sesión 2, simplemente delega cada llamada al wrapper. La caché y el fallback son automáticos.

**Archivos que vamos a crear o tocar (resumen):**

| Archivo | Estado |
|---|---|
| `estimator/app/services/cache.py` | NUEVO |
| `estimator/app/services/llm_wrapper.py` | NUEVO |
| `estimator/app/dependencies.py` | NUEVO |
| `estimator/app/services/llm_service.py` | refactor (delega al wrapper) |
| `estimator/app/routers/estimations.py` | añade endpoint `/estimate/stream` |
| `estimator/app/schemas/estimation.py` | añade `cache_hit` y `cost_usd` |
| `estimator/app/static/sse_demo.html` | NUEVO |
| `estimator/streamlit_app.py` | NUEVO |
| `estimator/docker-compose.yml` | añade servicio Redis |
| `estimator/pyproject.toml` | añade `litellm`, `redis`, `sse-starlette`, `streamlit`, `httpx` |

---


## Bloque 3 — Settings y dependencias (8 min)


### 3.1 — `pyproject.toml`

Cinco runtime deps nuevas:

- `litellm>=1.50` — abstracción unificada multi-proveedor con `Router` y fallbacks
- `redis>=5.0` — cliente sync (suficiente para caché en línea de petición)
- `sse-starlette>=2.1` — `EventSourceResponse` con manejo correcto del formato SSE (FastAPI **no** trae `fastapi.sse`, ojo)
- `streamlit>=1.40` — interfaz de chat
- `httpx>=0.27` — promovido de dev-deps a runtime para que Streamlit haga `httpx.stream()`
Y una dev-dep:
- `fakeredis>=2.20` — Redis embebido para los tests

**Archivo:** `estimator/pyproject.toml`


### 3.2 — `app/config.py`

Añadir 7 campos al `Settings`. **Punto sutil:** el validator de Sesión 2 forzaba que sólo la key del proveedor activo estuviera presente. Como ahora LiteLLM puede llamar a cualquiera de los dos, **relajamos** la regla: con tener al menos una key, vale.

```python
@model_validator(mode="after")
def validate_at_least_one_api_key(self) -> "Settings":
    if not self.OPENAI_API_KEY and not self.ANTHROPIC_API_KEY:
        raise ValueError("At least one of OPENAI_API_KEY or ANTHROPIC_API_KEY must be set")
    return self
```
**Archivo:** `estimator/app/config.py:33-39`


---


## Bloque 4 — La capa de caché (13 min)


### 4.1 — La política: exact-match (y por qué)

Antes de mirar el código, decidamos **qué tipo de caché queremos**. Hay tres familias clásicas para LLMs:

| Política | Cómo identifica un hit | Cuándo brilla | Cuándo falla |
|---|---|---|---|
| **Exact-match** (la nuestra) | Hash determinista del input completo | Cualquier carga con repetición literal: idempotencia de retries, reintentos del cliente, demos repetibles, tests con fixtures fijas | Si el usuario reformula la misma pregunta con otras palabras → miss |
| **Semántica** (embeddings + similitud) | Embedding del input + threshold de similitud coseno | Reformulaciones, sinónimos, párrafos parafraseados | Necesita vector store, embeddings (coste extra), tuning del threshold; falsos positivos peligrosos en prompts críticos |
| **Prefix / KV-cache** del proveedor | El proveedor reutiliza la KV de tokens compartidos al inicio del prompt | System prompt largo + user message corto, queries en serie | Sólo aplica al prompt processing (input tokens), no evita la generación; depende del proveedor |
**Decisión para Sesión 3: exact-match.** Razones:

1. **Educacional.** Una clave determinista es trivial de razonar y depurar. El alumno entiende qué entra, qué sale, y por qué. Una caché semántica esconde decisiones (qué umbral, qué embedding) que distraen del objetivo de la sesión.
1. **Cobertura suficiente.** En este servicio la “misma transcripción” se manda muchas veces durante los demos en vivo, en los reintentos del cliente, en idempotencia de queues. Exact-match cubre el 80% del valor.
1. **Coste cero adicional.** No hay embeddings que pagar, ni vector DB que mantener. Sólo Redis.
1. **Es la rampa hacia RAG.** En el módulo siguiente añadimos embeddings + retrieval. La caché semántica es **el mismo problema** (similitud entre inputs) y se construye con las mismas piezas. Hoy aprendemos exact-match; en el próximo módulo lo extendemos.
> **Antipatrón que queremos evitar:** “cachear sólo por hash de la transcripción”. Si el usuario cambia el formato de los ejemplos (`example_format=json`) o el output (`PROMPT_OUTPUT_STRUCTURED`), la respuesta correcta cambia — pero un hash sólo del input devolvería la respuesta vieja. **Esto es cache poisoning involuntario.** Por eso la clave incluye el system prompt íntegro (siguiente sección).

### 4.2 — Diseño de la clave: por qué estos cinco campos

La caché es **función pura del input al modelo**. Si dos llamadas son indistinguibles desde el punto de vista del LLM, deben dar la misma respuesta y compartir entrada en caché. Si una de las dos puede dar respuesta distinta, **deben tener claves distintas**.

Eso lleva a esta firma:


### [Slide 2 - Cache key anatomy]

```python
EstimationCache.make_key(
    system_prompt=...,    # 1. instrucción completa al modelo
    user_message=...,     # 2. transcripción tal cual la verá el LLM
    model=...,            # 3. qué modelo va a responder
    max_tokens=...,       # 4. presupuesto de salida
    thinking_budget=...,  # 5. tokens de razonamiento (Anthropic)
)
```
Justificación campo a campo:

| # | Campo | Por qué cambia la respuesta | Ejemplo en Sesión 2/3 |
|---|---|---|---|
| 1 | `system_prompt` íntegro | El prompt define rol, tono, formato y los ejemplos CAG. Cambia → respuesta cambia. | Cambiar `ACTIVE_OUTPUT_PROMPT` de `BASIC` a `STRUCTURED` (`llm_service.py:62`). Pasar de 
um_examples=3` a 
um_examples=5`. Cambiar `example_format` de `markdown` a `json`. **Todos esos knobs viven *****dentro***** del system prompt** — incluirlo íntegro nos invalida la caché gratis. |
| 2 | `user_message` | Es la entrada del usuario. Cambio trivial → respuesta distinta. | El `user_message` puede ser la transcripción tal cual (modo 
one`/`inline_cleaning`) o las requirements extraídas (modo `two_phase`). Se cachean por separado, lo cual es correcto. |
| 3 | `model` | Modelos distintos generan respuestas distintas con el mismo prompt. | Cuando el usuario pasa `model: "gpt-4o"` por petición, queremos clave distinta a `model: "gpt-4o-mini"`. |
| 4 | `max_tokens` | Si el límite es bajo, la respuesta llegará truncada (`finish_reason="length"`). Cachear truncadas como completas envenena. | Demo de Sesión 2 con `max_tokens=200` para forzar truncado. |
| 5 | `thinking_budget` | Anthropic con extended thinking produce respuestas distintas (mejor calidad, más coste). | Demo opcional con `thinking_budget=2048`. |
**¿Qué *****no***** incluimos en la clave?**
- `cache_ttl`, `redis_url`, `LLM_RETRIES`, `LLM_TIMEOUT` → son **operativos**, no afectan a la respuesta.
- `cost_usd`, `latency_ms`, `provider` → son **resultantes**, parte de la respuesta cacheada, no del input.
- `request_id`, timestamps, headers → son **metadata de transporte**, no input al LLM.

Cada vez que dudes “¿incluyo X en la clave?”, pregunta: *“¿una llamada con X distinto al actual podría dar otra respuesta?”*. Si la respuesta es sí, va dentro.

**El truco del system prompt como invalidador automático.** Como el system prompt incluye los ejemplos CAG, los formatos y el output prompt, **cualquier knob de Sesión 2 que el instructor cambia en vivo modifica el system prompt** → cambia el hash → cache miss → la siguiente request paga tokens y refleja el cambio. **No hace falta un botón “flush cache”** durante los demos. Esto es el demo más potente del Bloque 9.


### 4.3 — Implementación: SHA-256 + JSON canónico

```python
@staticmethod
def make_key(*, system_prompt, user_message, model, max_tokens, thinking_budget) -> str:
    payload = json.dumps({
        "system_prompt": system_prompt,
        "user_message": user_message,
        "model": model,
        "max_tokens": max_tokens,
        "thinking_budget": thinking_budget,
    }, sort_keys=True)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"estimation:{digest}"
```
Tres detalles que merecen explicación en clase:

- `**json.dumps(..., sort_keys=True)**`: la serialización debe ser **canónica**. Sin `sort_keys`, dos diccionarios con las mismas claves en orden distinto (`{"a":1,"b":2}` vs `{"b":2,"a":1}`) producirían payloads distintos → hashes distintos → falsos miss. `sort_keys=True` garantiza el mismo bytes-on-disk para el mismo input lógico.
- **SHA-256 vs MD5/SHA-1**: SHA-256 es resistente a colisiones para nuestra escala (millones de entries) y la performance es irrelevante (hashing de unos pocos KB). MD5/SHA-1 funcionarían pero son anti-patrón en código nuevo.
- **Prefijo **`**estimation:**`: namespace explícito en Redis. Permite `KEYS estimation:*` para inspección y `FLUSHDB` selectivo si añadimos otros namespaces (ej. embeddings cache en el módulo siguiente). En Redis es convención.
**¿Por qué no usar el system_prompt + user_message tal cual como clave?** Porque Redis tiene un límite teórico de 512MB por clave pero límite práctico para inspección humana — y tu system prompt con CAG puede pesar 20-50KB. Hashearlo da una clave de longitud fija (64 hex chars) que cabe en logs, dashboards y `redis-cli KEYS`.

**Archivo:** `estimator/app/services/cache.py:31-49`


### 4.4 — Operación: TTL, fallos, invalidación

**TTL = 24 h (**`**CACHE_TTL=86400**`**).** Cuatro razones:

1. **Suficiente para idempotencia y demos.** Las repeticiones útiles (cliente que reintenta, instructor que repite el demo, queue que re-procesa) ocurren en minutos u horas, no días.
1. **Acota la deuda en caso de bug.** Si cacheamos algo “sucio” (ej. un proveedor devolvió garbage o nuestro prompt tenía un typo), el problema desaparece solo en ≤24 h sin intervención.
1. **Memoria acotada.** Sin TTL, cada transcripción única viviría para siempre. Con TTL de 24 h, el working set queda contenido al volumen de un día.
1. **Compatible con redespliegues.** Si tocas el código y lo subes, en ≤24 h la caché vieja se evapora sola. Para invalidación inmediata, `FLUSHDB`.
`**setex(key, ttl, payload)**` combina `SET` y `EXPIRE` en **una operación atómica**. Sin atomicidad, una key podría quedarse sin TTL si Redis se reinicia entre ambas operaciones — fuga de memoria silenciosa.

**Graceful degradation cuando Redis cae.** `get()` y `set()` capturan `RedisError`:

```python
def get(self, key):
    try:
        cached = self.redis.get(key)
    except redis.RedisError as exc:
        log.warning("cache_get_failed", error=str(exc))
        return None       # comportamiento idéntico a un miss
    ...
```
Si Redis está caído, **el servicio sigue funcionando** — paga tokens, pero responde. La caché es **optimización**, no eslabón crítico. Es un patrón intencional: no quieres que un failover de Redis tumbe tu API.

**Invalidación manual** (cuando el instructor quiere forzar un escenario):

```bash
docker compose exec redis redis-cli FLUSHDB             # borra todo
docker compose exec redis redis-cli DEL estimation:abc  # borra una clave concreta
docker compose exec redis redis-cli KEYS 'estimation:*' # auditar
```
**Observabilidad.** Cada operación emite un log estructurado:

```plain text
cache_hit     key_prefix=estimation:7ab9def...
cache_miss    key_prefix=estimation:abc123...
cache_stored  key_prefix=estimation:abc123... ttl=86400
```
En el Bloque 8 vemos cómo esto pinta en JSON con `APP_ENV=production`.


### 4.5 — Cuándo este enfoque NO basta

Exact-match es honesto sobre sus límites. Estos casos **no se benefician**:

- **Reformulaciones:** “Necesitamos un CRM con auth” vs “El cliente pide una herramienta de gestión de contactos con login” → semánticamente equivalentes, hashes distintos, miss. Cargamos el LLM dos veces.
- **Variaciones de whitespace:** un retorno extra al final de la transcripción genera otra clave. Si te molesta, normaliza el `user_message` antes de hashear (lo veremos en el módulo de RAG).
- **Drift del proveedor:** OpenAI/Anthropic actualizan modelos sin cambiar el ID. Si `gpt-4o-mini` sirve respuestas distintas mañana, nuestra caché las sigue sirviendo viejas durante el TTL. Mitigación: cuando un proveedor anuncia una versión, fuerza `FLUSHDB`.
> **Mensaje para el alumno:** “Esta caché es la pieza más simple posible que aporta valor real. Para reformulaciones necesitas similitud semántica — y eso es **exactamente** el problema que ataca RAG con embeddings. Lo veremos en el siguiente módulo.”

### 4.6 — Demo cara a cara

Después de implementar el wrapper (Bloque 5) volveremos a esta caché y verificaremos:

```bash
TRANS=$(jq -Rs . < estimator/app/fixtures/long_transcription.txt)
curl -s localhost:8000/api/v1/estimate -d "{\"transcription\":$TRANS}" -H 'Content-Type: application/json' | jq '{cache_hit, cost_usd}'
# → cache_hit: false, cost_usd: 0.0042
curl -s localhost:8000/api/v1/estimate -d "{\"transcription\":$TRANS}" -H 'Content-Type: application/json' | jq '{cache_hit, cost_usd}'
# → cache_hit: true, cost_usd: 0.0042 (servida desde memoria)
docker compose exec redis redis-cli KEYS 'estimation:*'
# → ["estimation:7ab9..."]
```

---


## Bloque 5 — El LLMWrapper con LiteLLM (22 min)


### 5.1 — Por qué LiteLLM

OpenAI y Anthropic tienen SDKs distintos: distinto formato de mensajes (`system` separado vs en `messages`), distintos `finish_reason` (`"stop"` vs `"end_turn"`), distinto manejo de `usage`. En Sesión 2 vivíamos con un `if settings.LLM_PROVIDER == "openai": ...` y dos funciones espejo (`_call_openai`, `_call_anthropic`). LiteLLM las unifica.

Bonus: LiteLLM trae un `**Router**` que maneja **fallbacks declarativos**, retries y timeouts.


### 5.2 — Configuración del Router


### [Slide 3 - Fallback flow]

```python
self.router = Router(
    model_list=[
        {"model_name": "estimator", "litellm_params": {"model": primary_model, "api_key": openai_api_key, "timeout": timeout}},
        {"model_name": "estimator", "litellm_params": {"model": fallback_model, "api_key": anthropic_api_key, "timeout": timeout}},
    ],
    fallbacks=[{"estimator": ["estimator"]}],
    num_retries=num_retries,
)
```
**El truco**: ambos deployments comparten el `model_name` lógico (`"estimator"`). Cuando llamamos a `router.completion(model="estimator", ...)` LiteLLM elige el primero del listado y, si falla, prueba el segundo.

**Archivo:** `estimator/app/services/llm_wrapper.py:81-103`


### 5.3 — Las dos primitivas

`complete()` — bloqueante, full response:

1. Calcula la cache key
1. Si HIT, devuelve el cached con `cache_hit=true`
1. Si MISS, despacha a Router (o a `litellm.completion` directo si hay `model_override`)
1. Normaliza la respuesta (mismo dict que devolvían `_call_openai/_call_anthropic` en Sesión 2 + `cost_usd` y `cache_hit`)
1. Guarda en caché y devuelve
**Archivo:** `estimator/app/services/llm_wrapper.py:111-160`

`complete_stream()` — yield de chunks:

- Si HIT, replay del texto cacheado como un único chunk (el cliente ve la respuesta “instantánea”)
- Si MISS, `stream=True` y yield delta-a-delta; al terminar cachea el texto completo
- **Contrato del chunk**: cada `yield` devuelve el delta literal que LiteLLM nos pasa, **incluyendo cualquier **`**\n**`** interno**. El wrapper no normaliza ni filtra: el delta puede ser `"##"`, `" Project"`, `" summary\n\nThis is..."` — un solo chunk puede contener saltos de línea. Esto importa cuando los chunks viajan por la red (ver subsección 5.7).
**Archivo:** `estimator/app/services/llm_wrapper.py:162-225`


### 5.4 — Coste y proveedor inferidos del modelo

La pricing table vive en `MODEL_COSTS` al inicio del módulo (`llm_wrapper.py:30-37`). Podemos añadir modelos nuevos sin tocar la lógica.

`_provider_from_model("claude-haiku-4-5-20251001")` → `"anthropic"`. Eso preserva el campo `provider` en la respuesta sin hardcodear nada.

**Archivo:** `estimator/app/services/llm_wrapper.py:39-58`


### 5.5 — Refactor de `llm_service.py`

`generate_estimation()` y `extract_requirements()` ahora llaman a una única función `_invoke_llm()` que delega al wrapper. Eso da:
- **Tests estables**: monkeypatching `_invoke_llm` reemplaza ambas llamadas
- **Cache automático en two-phase**: tanto la fase de extracción como la fase final pasan por el wrapper, así que la fase 1 también se cachea

**Archivo:** `estimator/app/services/llm_service.py:115-136`


### 5.6 — `dependencies.py`

```python
@lru_cache
def get_cache() -> EstimationCache: ...

@lru_cache
def get_llm_wrapper() -> LLMWrapper: ...
```
Singletons inyectables vía `Depends(get_llm_wrapper)`. **Por qué **`**lru_cache**`: el `Router` de LiteLLM y la conexión a Redis son objetos pesados — uno por proceso es suficiente.

**Archivo:** `estimator/app/dependencies.py`


### 5.7 — Caso real: el bug del parser SSE (war story didáctica)

Esta subsección documenta un bug real que apareció probando Streamlit en vivo y que cuenta una lección importante sobre el contrato entre `complete_stream` y el transporte SSE. Vale la pena contarlo en clase.

**Síntoma.** En Streamlit la respuesta llegaba en streaming, pero al terminar se quedaba como “un chorro de caracteres mezclados”: se veían los símbolos de markdown (`##`, `|`, `-`) pero **sin estructura** — todo en una sola línea, sin headings, sin tabla, sin lista. La estimación era ilegible.

**Reproducción mental.** Imagina que `wrapper.complete_stream()` cede este chunk:

```plain text
"## Project summary\n\nWe will build..."
```
El endpoint SSE hace:

```python
yield {"event": "token", "data": chunk}
```
¿Qué pone `sse-starlette` en el cable? **Aplica el spec SSE**: cualquier `\n` dentro de `data` lo divide en **múltiples líneas **`**data:**` dentro del *mismo* mensaje, terminado con una línea en blanco:

```plain text
event: token
data: ## Project summary
data:
data: We will build...
                              ← línea en blanco = fin del mensaje
```
**El error del cliente.** Nuestro parser inicial en `streamlit_app.py` y `sse_demo.html` recorría las líneas y emitía cada `data:` por separado, sin reconstruir el contenido original:

```python
# CÓDIGO BUGGY ❌
for raw_line in response.iter_lines():
    if raw_line.startswith("data:"):
        yield raw_line[5:].lstrip()       # un yield por cada línea data:
```
Resultado: yieldeábamos `"## Project summary"`, `""`, `"We will build..."` como chunks separados sin ningún `\n` entre ellos. El acumulado en Streamlit era `"## Project summaryWe will build..."` — una sola línea, sin estructura, imposible de renderizar como markdown.

**El fix correcto** (ya aplicado en `streamlit_app.py:32-67`): acumular las líneas `data:` por mensaje, **unirlas con **`**\n**`, y emitir un único yield al ver la línea en blanco que cierra el mensaje:

```python
# CÓDIGO CORRECTO ✅
data_lines = []
for raw_line in response.iter_lines():
    if raw_line == "":
        if data_lines:
            yield "\n".join(data_lines)   # un yield por mensaje SSE
            data_lines = []
        continue
    if raw_line.startswith("data:"):
        # SSE framing: exactamente un espacio tras "data:" es framing.
        data_lines.append(raw_line[6:] if raw_line.startswith("data: ") else raw_line[5:])
```
**¿Por qué fallamos al principio?** Porque la versión naive “funciona” cuando los chunks no contienen `\n` (que es la mayor parte del flujo: la mayoría de los deltas que devuelve el LLM son tokens cortos como `" Project"`, `" summary"`). Sólo se rompe cuando un chunk tiene un salto de línea **dentro** — y eso pasa precisamente en los lugares importantes de un markdown: cierre de heading, salto entre filas de tabla, separación entre párrafos. La estructura visible. Y ahí es donde el bug es más visible.

**Lección general que vale para cualquier transporte SSE:**

1. El productor (`complete_stream` aquí) cede strings sin restricciones — pueden contener cualquier carácter.
1. El transporte SSE sólo es “byte-clean” si entiendes que **el spec dice que **`**\n**`** interno se reparte en múltiples **`**data:**`.
1. El parser cliente **debe** acumular líneas `data:` por mensaje y reunirlas con `\n`. No es opcional.
Cualquier cliente SSE estándar (`EventSource` del navegador, `sse.js`, etc.) hace esto por ti porque está en el spec. Si escribes un parser a mano (como hicimos con `httpx.stream` + `iter_lines`), es responsabilidad tuya — y este bug es la prueba.

**Mejora paralela en Streamlit.** Aprovechamos para cambiar `st.write_stream(...)` por el patrón canónico **placeholder + **`**st.markdown**`:

```python
with st.chat_message("assistant"):
    placeholder = st.empty()
    full_response = ""
    for chunk in stream_estimation(prompt):
        full_response += chunk
        placeholder.markdown(full_response + "▍")   # ▍ = cursor visual
    placeholder.markdown(full_response)              # render final, sin cursor
```
Con este patrón, **cada delta llama explícitamente a **`**st.markdown**` con el texto acumulado. Markdown se re-renderiza en cada chunk con la estructura que tenga disponible (las tablas y headings se forman en cuanto llegan los `\n` que los cierran). El render final (sin “▍”) es markdown limpio garantizado.

**Test de regresión.** Bloqueamos el bug con un test que verifica el contrato del lado servidor: un chunk multi-línea **debe** salir como múltiples `data:` por el cable.

```python
def test_stream_endpoint_serialises_multiline_chunk_as_multiple_data_lines():
    stub = _StubWrapper(chunks=["## Project summary\n\nThis is the body."])
    ...
    body = response_body_decoded
    assert "data: ## Project summary" in body
    assert "data: This is the body." in body
```
**Archivo:** `estimator/tests/test_estimate_stream.py:42-65` — el test deja documentado para los próximos años *por qué* los clientes deben unir `data:` con `\n`.

> **Para el aula:** “Cuando uses cualquier wrapper de LLM con streaming en una arquitectura distribuida, **piensa en cuántas capas de transporte traversa cada chunk**. Cada capa puede transformar tu payload si no entiendes su semántica. Aquí teníamos: LiteLLM → wrapper → endpoint → sse-starlette (capa 1, byte-correcta) → cable HTTP → httpx (capa 2, byte-correcta) → nuestro parser (capa 3, **incorrecta**) → `st.write_stream` (capa 4). El bug estaba en la capa 3, pero sólo se hacía visible cuando llegaba a la capa 4. Esto es típico — leed el spec del transporte que estáis consumiendo.”

---


## ☕ Break — 10 min

**Punto de corte natural.** Hasta aquí hemos construido el corazón nuevo del backend: el wrapper, la caché y la integración con `llm_service.py`. La segunda mitad es más visual: endpoint SSE, Streamlit como cliente, logs en JSON, demos en directo y tests.

Antes de cortar, dejad esto en marcha en otra terminal para que vuelva caliente:

```bash
cd /Users/antonioperez/projects/ia/ai-engineering/estimator
docker compose up --build -d   # detached, levanta app + Redis en background
docker compose logs -f estimator   # opcional: en otra ventana, para ver logs al volver
```
Al volver, los primeros comandos del Bloque 9 (demos) atacan directamente esa stack ya levantada — sin esperas ni rebuilds.


---


## Bloque 6 — Endpoint SSE (13 min)


### 6.1 — Por qué SSE (y no polling, long-polling, WebSockets)

Tenemos **un dato que nace en el servidor (LLM tokens) y queremos mostrarlo conforme llega en el cliente**. Cuatro maneras clásicas de hacerlo:

| Tecnología | Cómo funciona | Coste/Complejidad | Encaje con LLMs |
|---|---|---|---|
| **Polling** (`setInterval` + `GET /status`) | El cliente pregunta cada N ms | Bajo, pero N requests/segundo aunque no haya datos | Pésimo — desperdicia recursos y añade latencia mínima de N ms |
| **Long-polling** | Cliente abre request, servidor la deja colgada hasta tener datos, cliente vuelve a abrir | Medio — fácil de programar pero gasta una conexión por respuesta | Funciona, pero se rompe la animación entre respuestas |
| **WebSockets** | Conexión bidireccional persistente (`ws://`) | Alto — handshake especial, proxies/CDNs/firewalls a veces los bloquean, librerías cliente/servidor pesadas | Sobreingeniería: no necesitamos canal de subida ni multiplexación |
| **SSE** (la nuestra) | Una respuesta HTTP que **no se cierra**; el servidor hace `flush` por chunks | Bajo — es HTTP plano, no necesita protocolo nuevo | **Encaje natural**: el LLM emite tokens unidireccionales, exactamente lo que SSE transporta |

### [Demo interactiva streaming usando SSE]

**Por qué SSE gana para este proyecto en concreto:**

1. **Es HTTP plano.** Atraviesa cualquier proxy, balanceador, CDN, firewall corporativo y nginx out-of-the-box. El día que despleguéis detrás de un Cloudflare/ALB, no hay configuración especial.
1. **Soporte nativo en el navegador.** La API estándar `EventSource` reconecta automáticamente, gestiona último-evento-recibido y notifica al servidor con `Last-Event-ID`. (En nuestro demo HTML usamos `fetch` + `ReadableStream` por una limitación: `EventSource` sólo hace GET, y nuestro endpoint es POST. Es la única razón).
1. **Unidireccional como el caso de uso.** El LLM no acepta entrada del cliente a mitad de la generación. Una conexión half-duplex es exactamente lo que el dominio pide. Usar WebSockets aquí sería como usar un avión para cruzar la calle.
1. **Format human-readable.** El cable SSE se lee con `curl -N`. Eso es **enorme** para enseñar y debuggear: no hay binarios opacos, no hay framing especial. Si algo va mal, lo ves con un curl.
> **Nota sobre el “tooling tax”.** Cada tecnología que metes en el stack es deuda. WebSockets traen `socket.io` o `websockets`, gestión de heartbeats, reconnect logic, configuración de proxies… SSE trae **una librería server-side** y un fragmento de `fetch` cliente. Pedagogía y producción agradecen la simplicidad.

### 6.2 — `sse-starlette`: por qué necesitamos una librería (y no `StreamingResponse` a mano)

`fastapi.sse` **no existe**. Mucha gente lo busca; por eso lo recordamos en el guion. La librería real es `sse-starlette`.

¿Y por qué no usar `StreamingResponse` de Starlette directamente y formatearnos los `data:` a mano? Porque hay cuatro detalles del spec SSE que `sse-starlette` resuelve por nosotros:

1. **Framing CRLF.** El spec pide `\r\n` entre líneas y `\r\n\r\n` como separador de mensajes. Si lo escribes a mano, casi siempre te equivocas con `\n` y los proxies/buffers de algunos navegadores no flushean correctamente.
1. **Multi-line **`**data:**`**.** Si el chunk contiene `\n`, hay que partirlo en múltiples líneas `data:`. `sse-starlette` lo hace solo. Cuando lo haces a mano, te olvidas y terminas con un parser cliente roto (lo vivimos en la subsección 5.7).
1. **Keep-alive.** Cada 15 s manda un comentario (`: ping`) para que proxies que matan conexiones inactivas no cierren el túnel. Sin esto, una respuesta de un LLM que tarde 30 s puede colgarse a los 25 s de inactividad sin tokens.
1. **Cierre limpio en disconnect.** Cuando el cliente cierra el navegador, `sse-starlette` cancela el generador async, liberando recursos del servidor (incluida la conexión al LLM). Sin esto, generaciones abandonadas siguen consumiendo tokens.
```python
from sse_starlette.sse import EventSourceResponse

@router.post("/estimate/stream")
async def create_estimation_stream(request: StreamEstimationRequest, wrapper = Depends(get_llm_wrapper)):
    system_prompt = build_system_prompt()

    async def event_generator():
        loop = asyncio.get_running_loop()
        chunks = wrapper.complete_stream(...)

        def _next_chunk():
            try:
                return next(chunks)
            except StopIteration:
                return None

        while True:
            chunk = await loop.run_in_executor(None, _next_chunk)
            if chunk is None:
                break
            if chunk:
                yield {"event": "token", "data": chunk}
        yield {"event": "done", "data": "[DONE]"}

    return EventSourceResponse(event_generator())
```

### Por qué `loop.run_in_executor` (y por qué importa)

Punto clave que **suele aparecer en una entrevista de async Python**: nuestro wrapper es síncrono (`LiteLLM Router.completion` no es async). Si dentro de `event_generator` (que es async) hicieramos `for chunk in chunks` directamente, **bloqueamos el event loop completo de FastAPI mientras esperamos al LLM**. Eso significa:

- Otros endpoints del proceso quedan congelados durante esos 8-15 s de la generación.
- Si llegan dos requests al stream a la vez, se serializan: la segunda no empieza hasta que la primera acaba.
- Si configuras 4 workers de uvicorn, sólo 4 streams concurrentes — cada uno acaparando un proceso entero.
`loop.run_in_executor(None, _next_chunk)` mueve el 
ext(chunks)` a un **thread pool** (el default executor). El event loop queda libre para servir otros endpoints mientras ese thread espera al LLM. Tras el `await`, FastAPI vuelve al generador y emite el chunk.

> **Patrón general:** cualquier librería síncrona que metas dentro de un endpoint async (Redis-py sync, requests, SDKs de proveedores antiguos…) **debe** envolverse en `run_in_executor`. La alternativa es usar la versión async de la librería (`redis.asyncio`, `httpx`, etc.). En este proyecto LiteLLM `Router` no tiene `acompletion` con `stream=True` consistente, así que `run_in_executor` es la opción robusta.
**Archivo:** `estimator/app/routers/estimations.py:55-99`


### 6.3 — Decisión deliberada: stream simple vs blocking rico

El endpoint streaming **no** soporta `preprocessing="two_phase"` ni `evaluate=true`. Esto es **intencional**, no falta de tiempo.

**Por qué:**

- **Two-phase (extracción + estimación).** En `two_phase`, primero extraemos requirements (un LLM call), después estimamos sobre las requirements (segundo call). Si streameáramos los dos:
  - Los tokens de la fase 1 (lista de requirements en bullets) llegarían al cliente antes que los de la fase 2 (estimación final). El usuario vería primero un párrafo de requirements y luego, sin transición clara, otro párrafo distinto. **Contamina la UX.**
  - Para hacerlo bien tendríamos que diseñar eventos diferenciados (`event: extraction_phase`, `event: final_phase`) y un cliente que los pinte en zonas distintas. Más complejidad, mismo dominio.
  - Conclusión: **two-phase es una decisión de procesamiento, streaming es una decisión de transporte. No los mezclamos.** Si quieres dos fases, usa el endpoint blocking que devuelve ambas separadas en JSON (`extracted_requirements` + `estimation`).
- `**evaluate=true**`**.** La validación estructural (`evaluate_estimation_structure`) **necesita el texto completo** para verificar que la suma de horas coincide con el total declarado, que la tabla está cerrada, etc. No tiene sentido validar tokens parciales. Streamearíamos un campo `validation` vacío que sólo se rellenaría al final — confuso para el cliente.
**Solución que tomamos:** un schema más pequeño y específico (`StreamEstimationRequest`) con sólo `transcription`, `model`, `max_tokens`. Si el alumno necesita validation o two-phase, usa `POST /estimate`. Cada endpoint hace **una sola cosa bien**.

> **Lección de diseño de APIs:** **resistir la tentación de unificar.** Es tentador hacer un único `POST /estimate` con un parámetro `stream: bool`. Pero los contratos son distintos (response model JSON vs SSE), las features son distintas (validation no aplica a stream), los errores se transportan distinto, los timeouts son distintos. Dos endpoints separados son más honestos.
**Archivos:** `estimator/app/routers/estimations.py:56-99` (endpoint), `estimator/app/schemas/estimation.py:99-105` (schema simple).


### 6.4 — Cliente HTML: por qué (y la trampa del CRLF)

El demo HTML (`/static/sse_demo.html`) cumple **dos funciones pedagógicas** distintas que conviene separar:

1. **Demostrar que el endpoint es consumible por cualquier cliente HTTP**, sin depender de `httpx` ni de Streamlit. Si el alumno escribe un cliente Vue/React mañana, el patrón `fetch` + `ReadableStream` es exactamente el mismo.
1. **Hacer visible el cable.** El `<div id="result">` muestra texto plano (`textContent`, no `innerHTML`). El alumno ve los tokens crudos llegando, sin render markdown, sin animaciones. Es un osciloscopio del SSE.
**Por qué **`**fetch**`** + **`**ReadableStream**`** y no **`**EventSource**`**:** la API `EventSource` del navegador es la forma estándar de consumir SSE pero **sólo hace GET**. Nuestro endpoint es POST (porque la transcripción puede ser muy larga, no cabe cómodamente en query string). La alternativa idiomática es `fetch` con un `ReadableStream` y un parser SSE manual. Tres líneas de truco que merecen mostrarse.


### La trampa que casi nos cuesta el demo: CRLF

`sse-starlette` cumple el spec SSE al pie de la letra: usa `\r\n` (CRLF) entre líneas y `\r\n\r\n` como separador de mensaje. **Esto lo descubrimos en vivo durante la sesión**: el demo HTML mostraba `Done in 28.5s` pero el `<div>` quedaba vacío.

Diagnóstico (con `curl ... | xxd`):

```plain text
event: token\r\ndata: ##\r\n\r\nevent: token\r\ndata:  Small\r\n\r\n...
```
`\r\n\r\n` (`0d 0a 0d 0a`) **no es lo mismo que **`**\n\n**`** (**`**0a 0a**`**)**. Un parser que hace `buffer.split('\n\n')` nunca encuentra el separador y acumula todo el stream en el carryover hasta que la conexión se cierra. Resultado: cero tokens pintados, conexión completada en 28.5 s, demo embarazoso.

**Fix:** split por regex que acepta ambos terminadores.

```javascript
// Acepta CRLF (spec SSE) y LF (servidores laxos).
const messages = buffer.split(/\r?\n\r?\n/);
buffer = messages.pop() ?? '';
for (const message of messages) {
    for (const line of message.split(/\r?\n/)) {
        // ... event: / data: / ...
    }
}
```
**Por qué no se nota en Streamlit:** `httpx.iter_lines()` en Python normaliza ambos terminadores transparentemente. Trabajando con la API de alto nivel, no notas la diferencia. En el navegador trabajamos con bytes crudos del `ReadableStream`, así que la responsabilidad es nuestra.

> **Mensaje para el alumno:** “Cualquier librería de alto nivel que uses está abstrayendo decisiones del transporte por debajo. Cuando bajas un nivel — porque querías control, performance o portabilidad — heredas esas decisiones. **Lee siempre el spec antes de escribir un parser, aunque parezca obvio.**” Esta es la segunda war story (la primera fue la del 5.7 con multi-line `data:`).
**Archivo:** `estimator/app/static/sse_demo.html`


---


## Bloque 7 — Streamlit como cliente real (8 min)

> **Conexión con Bloque 1:** aquí cerramos el círculo. Si elegisteis la opción A o C en el ejercicio, esta es la versión que **debería** quedar.

### 7.1 — Decisión: HTTP, no in-process

La pregunta que hicimos en el Bloque 1 (¿cómo invocar al LLM desde Streamlit?) tiene **una respuesta clara** ahora: Streamlit es un **cliente HTTP** del backend, **no un segundo backend**. Lo justificamos en cuatro ejes.

**Eje 1 — Separación de procesos = separación de fallos.** Streamlit y FastAPI son procesos distintos. Si Streamlit cuelga (infinite loop en un widget), el backend sigue sirviendo a la API. Si el backend cae, Streamlit muestra un error claro y se recupera al volver. Si los acoplas in-process (importas el wrapper en `streamlit_app.py`), una excepción no capturada en cualquier capa tira la UI **y** la API simultáneamente.

**Eje 2 — El backend gana clientes “gratis”.** Un endpoint HTTP es consumible por:
- Streamlit (lo que tenemos)
- Una CLI con `httpx`
- Un widget en una intranet (`<script src=fetch...>`)
- Un cron job que dispare estimaciones desde un sistema externo
- Mañana: una app móvil, un Slack bot, un n8n workflow

Ninguno de esos tendría que volver a implementar el system prompt CAG, el wrapper, la caché, el fallback. Si la lógica vive en una librería importable, también podrías reusarla — pero entonces necesitas que **cada cliente** instale Python, instale las deps, configure el `.env` y mantenga sincronizados los `requirements`. La frontera HTTP es **la unidad de despliegue natural**.

**Eje 3 — Testing local del cliente sin tocar el backend.** Como Streamlit habla HTTP, podemos:
- Stubear el endpoint con `pytest-httpx` para tests del cliente.
- Apuntar Streamlit a un mock server (ej. `mock-server:8000`) durante demos sin internet.
- Cambiar `ESTIMATOR_API_BASE_URL` para apuntar a otra instancia (staging, prod, otro compañero) sin tocar código.

In-process pierde todo eso: necesitas mockear `LLMWrapper.complete_stream` con monkeypatch dentro del test de Streamlit.

**Eje 4 — Demuestra honestamente la arquitectura.** Streamlit consumiendo SSE en vivo es **el demo más potente** de la sesión. Si está in-process, los alumnos ven una llamada Python directa y se preguntan “¿pero esto sería igual desde un navegador real?”. Con HTTP, la respuesta es: *exactamente igual, lo estamos viendo*.

> **Antipatrón a evitar:** “voy a importar `LLMWrapper` desde Streamlit para que vaya más rápido (sin la latencia HTTP)”. La latencia HTTP localhost es de **microsegundos** comparada con los segundos del LLM. Optimizar ahí es como afilar un lápiz mientras la casa se quema.
**Archivo:** `estimator/streamlit_app.py:32-67`


### 7.2 — El parser SSE en `httpx` (cliente Python)

`httpx.stream(...)` con `iter_lines()` es la herramienta. Cumple las dos cosas que el navegador `fetch+ReadableStream` no hacía gratis:
- Normaliza CRLF y LF transparentemente (no nos pasa lo de la subsección 6.4).
- Decodifica UTF-8 incremental (importante con tokens multibyte como acentos).

Lo que **sí** tenemos que hacer a mano: acumular líneas `data:` por mensaje y unir con `\n` (subsección 5.7). Es la misma lógica que el HTML, sólo que en Python.

```python
def stream_estimation(transcription: str) -> Iterator[str]:
    with httpx.stream(
        "POST", STREAM_ENDPOINT, json={"transcription": transcription},
        timeout=httpx.Timeout(120.0, connect=10.0),
        headers={"Accept": "text/event-stream"},
    ) as response:
        response.raise_for_status()
        current_event = "token"
        data_lines: list[str] = []
        for raw_line in response.iter_lines():
            if raw_line == "":
                if data_lines:
                    payload_text = "\n".join(data_lines)
                    if current_event == "token":
                        yield payload_text
                    elif current_event == "error":
                        yield f"\n\n[error]{payload_text}"
                    elif current_event == "done":
                        return
                    data_lines = []
                current_event = "token"
                continue
            if raw_line.startswith("event:"):
                current_event = raw_line[6:].strip()
            elif raw_line.startswith("data:"):
                data_lines.append(raw_line[6:] if raw_line.startswith("data: ") else raw_line[5:])
```
**Decisiones puntuales que merecen explicación:**

- **Timeout 120s connect 10s.** Una estimación puede tardar 60 s. Si el connect tarda 10 s, hay un problema de red — abortar y mostrar error. Un único timeout grande es peor: tardamos 120 s en darnos cuenta de que el backend no está vivo.
- **Header **`**Accept: text/event-stream**`**.** No lo exige el spec, pero hace explícito al backend qué formato esperamos. Útil en logs y para clientes que negocian content-type.
- **Strip de un solo espacio tras **`**data:**`**.** El spec SSE define que `data: foo` lleva exactamente un espacio entre `:` y el contenido como **framing**, no como payload. Un `lstrip()` agresivo destruiría espacios significativos en el contenido.

### 7.3 — Patrón placeholder + `st.markdown` (no `st.write_stream`)

Originalmente usábamos `st.write_stream(stream_estimation(...))`. Funciona, pero tiene dos problemas que descubrimos en vivo:

1. **Detección automática de markdown frágil.** `st.write_stream` decide internamente si el chunk es markdown o texto plano. Cuando el chunk perdía `\n` (bug del 5.7) la detección caía a “plain text” y la respuesta final se renderizaba como un párrafo monoespacio con los `##` y `|` visibles.
1. **No tenemos control del cierre.** Cuando termina, `st.write_stream` hace un último render automático. Si hay errores parciales, se mezclan con el contenido.
El patrón canónico de chatbot LLM en Streamlit es **placeholder + **`**st.markdown**`** explícito**:

```python
with st.chat_message("assistant"):
    placeholder = st.empty()
    full_response = ""
    try:
        for chunk in stream_estimation(prompt):
            full_response += chunk
            placeholder.markdown(full_response + "▍")     # ▍ = cursor visual
        placeholder.markdown(full_response)               # render final, sin cursor
    except httpx.HTTPError as exc:
        full_response = f"Could not reach the estimator at `{STREAM_ENDPOINT}`:{exc}"
        placeholder.error(full_response)
    response = full_response

st.session_state.messages.append({"role": "assistant", "content": response})
```
**Ventajas concretas en este proyecto:**

- **Render markdown garantizado.** Cada delta llama `st.markdown(...)` con el texto acumulado. Las tablas y headings se renderizan **en cuanto llega el **`**\n**`** que los cierra**. El alumno ve la tabla armarse.
- **Cursor visual (“▍”).** Indica que algo sigue llegando. UX percibida cercana a ChatGPT/Claude.
- **Cierre limpio.** El `placeholder.markdown(full_response)` final reemplaza el cursor con el texto definitivo. No hay parpadeos.
- **Manejo de error explícito.** `placeholder.error(...)` muestra el mensaje en rojo si el backend no responde, sin contaminar la conversación.
- **Historial canónico.** Guardamos el texto en `st.session_state.messages` y la historia se re-pinta correctamente con `st.markdown` en cada rerun.
**Archivo:** `estimator/streamlit_app.py:69-81`


### 7.4 — Levantar el chat

```bash
# Terminal 1 — API + Redis
cd estimator && docker compose up

# Terminal 2 — Streamlit (cliente)
cd estimator && uv run streamlit run streamlit_app.py
```
Abrir `http://localhost:8501`, pegar `app/fixtures/long_transcription.txt` y ver la estimación construirse en vivo, con tabla y headings formándose.

**Sidebar instrumentada.** El sidebar muestra el endpoint, los modelos primary/fallback y el TTL de caché — datos leídos de `os.getenv` así que **reflejan el **`**.env**` sin hardcodear nada. Un alumno cambiando `PRIMARY_MODEL` en `.env` ve su elección en pantalla. Pequeño pero potente para el demo.


---


## Bloque 8 — Logging estructurado y observabilidad (5 min)

`structlog` ya estaba configurado en Sesión 2 (`app/main.py:11-33`). Aquí explicamos **por qué** la elección y **qué nos compra** en este proyecto.


### 8.1 — Eventos vs strings: el cambio de mentalidad


### [Slide 4 - Comparativa de logging]

Logging “clásico” (stdlib `logging`):

```python
logger.info(f"LLM call to{model} took{latency}ms, used{tokens} tokens, cost ${cost}")
```
Logging estructurado:

```python
log.info("llm_call_completed", model=model, latency_ms=latency, tokens_in=tin, tokens_out=tout, cost_usd=cost)
```
La diferencia parece estética. **No lo es.** En el primer caso, el log es **una cadena humana**. Para preguntar “¿cuál fue la latencia media de los llm_call_completed de hoy?” tienes que **parsearla con regex** desde tu sistema de logs. En el segundo caso, cada campo es **un atributo indexado** que tu sistema de logs (Datadog, Loki, CloudWatch, ELK) entiende nativamente.

**En este proyecto, eso significa:**

| Pregunta | Logging clásico | Logging estructurado |
|---|---|---|
| Cache hit rate de la última hora | `grep "cache_hit"` y contar manualmente | `event:"cache_hit" \/ stats count() by 1h` |
| Coste medio por modelo | Imposible sin parsear strings | `event:"llm_call_completed" \/ stats avg(cost_usd) by model` |
| ¿Qué request causó este error? | Buscar timestamp y rezar | Filtrar por `request_id` (bind context) |
| Latencia p95 cuando hay fallback | Imposible | `event:"llm_call_completed" \/ filter provider=anthropic \/ p95 latency_ms` |

### 8.2 — Por qué `structlog` (y no `logging` ni `loguru`)

Tres razones específicas para este proyecto:

1. **Dual rendering nativo.** Mismo código, dos salidas: **consola coloreada en dev**, **JSON una-línea en prod**. Con stdlib `logging` necesitas escribir un Formatter custom que serialice a JSON. Con `loguru` también es posible pero requiere boilerplate. `structlog` lo trae out-of-the-box (`ConsoleRenderer` vs `JSONRenderer`).
1. `**bind**`** para context propagation.** Puedes hacer `log = log.bind(request_id="abc")` en un middleware y todos los logs que ese request emita llevan el `request_id` automáticamente. Sin pasar el id como parámetro a 12 funciones. Esto es **enorme** para debugging.
1. **Procesadores componibles.** Cada paso (timestamper, level adder, exception formatter, renderer) es un proc independiente. Quitas o pones según el entorno. Ya tenemos esto en `app/main.py:18-32`.

### 8.3 — Cómo lo usamos en este proyecto

Cuatro lugares donde structlog gana:

```python
# 1. Wrapper — eventos del LLM
log.info("llm_call_completed", model=..., input_tokens=..., output_tokens=..., cost_usd=..., latency_ms=..., finish_reason=...)
# llm_wrapper.py:166-177

# 2. Cache — hit/miss/stored
log.info("cache_hit", key_prefix="estimation:7ab9...")
log.info("cache_miss", key_prefix="estimation:abc...")
log.info("cache_stored", key_prefix="estimation:abc...", ttl=86400)
# cache.py:62-77

# 3. Stream — eventos del streaming
log.info("llm_stream_started", model=...)
log.info("llm_stream_completed", latency_ms=..., chars=...)
# llm_wrapper.py:222-230

# 4. Errores con contexto
log.error("llm_call_failed", error_type=type(exc).__name__, error=str(exc), latency_ms=...)
```
Con esto, **una sola request** emite ~5 eventos: `cache_miss` → `llm_call_started` → `llm_call_completed` → `cache_stored` → respuesta. Un dashboard que cuente esos eventos te da el funnel completo.


### 8.4 — Render dev vs prod: por qué es vital

```python
if settings.APP_ENV == "production":
    renderer = structlog.processors.JSONRenderer()
else:
    renderer = structlog.dev.ConsoleRenderer()
```
**En desarrollo**, ves esto en consola:

```plain text
2026-05-07 14:23:01 [info     ] cache_hit       key_prefix=estimation:7ab9def
2026-05-07 14:23:01 [info     ] llm_call_completed  model=gpt-4o-mini  cost_usd=0.0042  latency_ms=8123
```
Color, alineado, fácil de leer mientras programas.

**En producción**, lo mismo se serializa como:

```json
{"event":"cache_hit","level":"info","timestamp":"2026-05-07T14:23:01.234Z","key_prefix":"estimation:7ab9def"}
{"event":"llm_call_completed","level":"info","timestamp":"2026-05-07T14:23:01.456Z","model":"gpt-4o-mini","cost_usd":0.0042,"latency_ms":8123}
```
Una línea, parseable, sin colores ANSI que ensucien el ingesta. Datadog/Loki/CloudWatch lo leen directamente, indexan los campos y permiten consultas tipo SQL.

**Cambio de modo:** una variable de entorno (`APP_ENV=production`). Sin tocar código. Ese es **el valor real** del logging estructurado: el código emite “datos”, la presentación es responsabilidad del sistema. Tu desarrollador junior lo lee con colores; tu pipeline de observabilidad lo come en JSON.


### 8.5 — Lo que NO debe ir en logs

Con structlog es tentador “loguearlo todo” porque cada campo es indexado. Cuidado con dos cosas:

- **Datos personales o sensibles.** La transcripción del usuario puede contener nombres, emails, IPs. **Loguear el **`**transcription**`** íntegro es un fallo de cumplimiento.** En este proyecto sólo logueamos `key_prefix` (los primeros 24 chars del hash, que no permite revertir al texto). Si necesitáis ver la transcripción para debug, usad un store separado con TTL corto y acceso restringido.
- **Cardinalidad alta.** Datadog cobra por unique values en algunos campos. `request_id` puede ser cualquier valor → cardinalidad infinita → cuidado. Logueadlo, pero no lo metáis como **dimension de métricas**.

### 8.6 — Demo en vivo

```bash
docker compose down
APP_ENV=production docker compose up
# en otra terminal
TRANS=$(jq -Rs . < estimator/app/fixtures/long_transcription.txt)
curl -s localhost:8000/api/v1/estimate -d "{\"transcription\":$TRANS}" -H 'Content-Type: application/json' > /dev/null
docker compose logs estimator --tail 20 | jq .
```
Esperado: cada línea es JSON parseable. Mostrad cómo `jq 'select(.event=="llm_call_completed") | .cost_usd'` te da los costes filtrados — eso es **observabilidad accionable**, no logging decorativo.


---


## Bloque 9 — Demos cara a cara (12 min)

> **Estructura pedagógica del bloque.** Los demos están **ordenados deliberadamente**: empezamos por el más visual y de éxito garantizado (cache hit), seguimos demostrando que tenemos control (auto-invalidación), exhibimos sofisticación técnica (streaming en CLI), demostramos resilencia (fallback) y cerramos en producción (logs JSON). Cada demo construye sobre el anterior: si el primero falla, deshazte de los siguientes y diagnostica. **Nunca demos sin haberlo probado en la última hora**: la subsección 0 del Quickstart al inicio existe precisamente para esto.

### 9.1 — Cache hit en directo

**Objetivo pedagógico:** que el alumno **vea** la latencia caer un orden de magnitud entre llamada y llamada idéntica.

```bash
TRANS=$(jq -Rs . < estimator/app/fixtures/long_transcription.txt)

# Miss — pagamos tokens, esperamos al LLM
time curl -s localhost:8000/api/v1/estimate \
  -H 'Content-Type: application/json' \
  -d "{\"transcription\":$TRANS}" | jq '{cache_hit, cost_usd, latency_ms}'

# Hit — servida desde Redis
time curl -s localhost:8000/api/v1/estimate \
  -H 'Content-Type: application/json' \
  -d "{\"transcription\":$TRANS}" | jq '{cache_hit, cost_usd, latency_ms}'

# Inspeccionar Redis
docker compose exec redis redis-cli KEYS 'estimation:*'
```
**Qué señalar mientras corre:**
- El `time` de la primera vs la segunda llamada (típico: 8 s → 30 ms). Es **visual**: el alumno cuenta los segundos de la primera, ve aparecer la segunda inmediatamente.
- `cost_usd` igual en ambas (el coste cacheado refleja lo que costó la llamada original — no estamos cobrando dos veces ni regalando datos).
- `cache_hit` cambia de `false` a `true`.
- En Redis, **una sola clave** `estimation:<sha256>` con TTL.

**Si el demo falla:** `docker compose exec redis redis-cli FLUSHDB` y empezar de cero. La primera llamada siempre será miss; tras ella, todas las idénticas son hit.


### 9.2 — Auto-invalidación al cambiar prompt (el demo “wow”)

**Objetivo pedagógico:** demostrar que **la elección del key composition** del Bloque 4 paga dividendos. Cualquier cambio en el system prompt invalida la caché por construcción, sin botones, sin coordinación.

Sin tocar nada más, en `estimator/app/services/llm_service.py:62`, cambiar:

```python
ACTIVE_OUTPUT_PROMPT = PROMPT_OUTPUT_BASIC      # ← antes
```
por:

```python
ACTIVE_OUTPUT_PROMPT = PROMPT_OUTPUT_STRUCTURED  # ← después
```
Salvar (uvicorn con `--reload` recarga sin reiniciar). Repetir la **misma** transcripción del demo 9.1:

```bash
curl -s localhost:8000/api/v1/estimate -d "{\"transcription\":$TRANS}" -H 'Content-Type: application/json' | jq '{cache_hit, cost_usd}'
```
Esperado: `cache_hit: false`. Por qué — la subsección 4.2 lo explica: la clave de caché incluye el system prompt íntegro, y `ACTIVE_OUTPUT_PROMPT` está dentro del system prompt, así que el hash cambia → miss → llamamos al LLM → respuesta nueva (con el formato estructurado nuevo).

**Qué señalar:**
- “No hemos hecho `FLUSHDB`. La caché se ha invalidado **sola**”.
- “Tampoco hemos versionado el prompt manualmente. La clave hace de versión implícita”.
- Esto es la diferencia entre **diseñar la clave bien** (Bloque 4) y “cachear por hash de la transcripción”. El segundo te obligaría a un botón “flush” cada vez que cambies un prompt — y ese botón siempre se olvidaría.


### 9.3 — Streaming SSE en CLI (el “osciloscopio” del cable)

**Objetivo pedagógico:** desmitificar SSE. Es texto plano. Lo ves con `curl`.

```bash
curl -N -X POST localhost:8000/api/v1/estimate/stream \
  -H 'Content-Type: application/json' \
  -d "{\"transcription\":$TRANS}"
```
**Qué señalar:**
- `-N` = `--no-buffer`. Sin esto curl bufferea hasta llenar línea o cerrar — y SSE nunca cierra. Demo común que falla por olvidarlo.
- Bloques `event: token` / `data: ...` apareciendo según los emite el LLM.
- Al final, `event: done / data: [DONE]`.
- Si la transcripción ya está cacheada, el bloque llega **entero** en un único mensaje SSE — porque `complete_stream` hace `yield cached_text` cuando hay hit. Es coherente con la decisión de la subsección 5.3.

**Demo bonus:** mostrar el byte exacto con `xxd`.

```bash
curl -s -X POST localhost:8000/api/v1/estimate/stream \
  -H 'Content-Type: application/json' \
  -d "{\"transcription\":$TRANS}" --max-time 5 | xxd | head -10
```
Aparecen `0d 0a 0d 0a` (CRLF) entre mensajes. Es el momento de recordar el bug del Bloque 6.4 — el demo HTML cayó por asumir `\n\n`. Entender la representación binaria evita ese tipo de bug.


### 9.4 — Fallback en directo (resiliencia que se ve)

**Objetivo pedagógico:** la promesa “si el proveedor cae, seguimos sirviendo” no es marketing. Lo ven.

1. Editar `estimator/.env`:
```plain text
OPENAI_API_KEY=sk-invalid-on-purpose
```
1. **Reiniciar uvicorn por completo** (no basta `-reload`):
```bash
docker compose restart estimator
```
  ⚠️ Recordar: `get_settings()` está cacheado con `@lru_cache`, hay que matar el proceso.

1. Lanzar una petición fresca (cambia un carácter de la transcripción para evitar cache hit):
```bash
curl -s localhost:8000/api/v1/estimate \
  -H 'Content-Type: application/json' \
  -d '{"transcription":"Different request to bypass cache. We need a CRM with auth and contacts. MVP six weeks."}' \
  | jq '{model, provider, cache_hit}'
```
**Qué señalar:**
- `provider: "anthropic"` en la respuesta, **aunque el primary sea OpenAI**. La caída se manejó automáticamente.
- En `docker compose logs estimator`: línea con `litellm` reintentando, y luego la llamada exitosa al fallback. El alumno ve **la cadena de retry en producción**.
- Latencia algo mayor (un retry extra), pero la respuesta llega — sin downtime visible al usuario.

**Restaurar:** revertir `.env` y `docker compose restart estimator`. Importante hacerlo antes de cerrar la sesión para que demos futuros funcionen.


### 9.5 — Logs en producción (observabilidad accionable)

**Objetivo pedagógico:** demostrar que el cambio `APP_ENV=development` → `production` convierte tu salida en algo que un sistema de observabilidad ingesta.

```bash
docker compose down
APP_ENV=production docker compose up -d
# Lanzar una petición fresca
curl -s localhost:8000/api/v1/estimate -d "{\"transcription\":$TRANS}" -H 'Content-Type: application/json' > /dev/null

# Ver los logs estructurados
docker compose logs estimator | grep -E '"event":' | tail -5 | jq .

# Y filtrar — esto es lo que harías en Datadog
docker compose logs estimator | grep '"event":"llm_call_completed"' | jq '.cost_usd'
```
**Qué señalar:**
- Cada línea es JSON. Sin escapes, sin colores ANSI, sin formato humano.
- `jq` puede filtrar por evento, agregar por modelo, sumar `cost_usd` — exactamente lo que tu pipeline de observabilidad hará.
- El `request_id` (si lo añadís en el middleware) permite correlacionar **todos los eventos** de una request. Bind context = trazabilidad gratis.

**Este demo cierra el bloque** porque conecta con el discurso completo de la sesión: cada feature que hemos añadido (cache, fallback, streaming) emite eventos estructurados que un equipo de operaciones puede explotar. Pasamos de “endpoint que llama al LLM” a “servicio observable”.


---


## Bloque 10 — Tests (4 min)


### 10.1 — Por qué tests en una sesión que ya tiene mucho contenido

Tres razones que merecen decirse en alto:

1. **Los demos del Bloque 9 son “tests visuales” caros.** Cada demo cuesta una llamada al LLM (segundos + $). Los tests son **una red de seguridad gratis** que corre en milisegundos. Si un cambio rompe la caché, lo detectamos en `pytest` antes de descubrirlo en directo frente a 30 alumnos.
1. **Tests con buenas fixtures dejan documentado el contrato.** `test_complete_with_model_override_bypasses_router` es **prosa ejecutable**: explica en 10 líneas qué hace el wrapper cuando hay override. Más útil que el docstring.
1. **Validan la decisión arquitectónica de “una sola seam”.** Como `_invoke_llm` es el único punto donde el código toca el wrapper, **un solo monkeypatch** mock-ea todo el sistema. Si esa decisión hubiera sido distinta (mocks por todas partes), los tests habrían crecido lineales con las features.

### 10.2 — Estrategias de mocking que usamos (y por qué cada una)

| Test | Mock estrategia | Razón |
|---|---|---|
| `test_estimate_endpoint.py` | `**monkeypatch**`** sobre **`**_invoke_llm**` del módulo `llm_service` | Es la única seam que necesitamos cortar. Aislada del wrapper, del Router, de Redis. Tests rápidos y deterministas. |
| `test_llm_wrapper.py` | `**unittest.mock.patch.object(wrapper.router, "completion")**` + `**fakeredis**` para la caché | Aquí queremos validar **el wrapper en sí**: que cachea, que llama bien al Router, que calcula coste. Mock-eamos el límite externo (LiteLLM) pero corremos la lógica real del wrapper y la caché. |
| `test_cache.py` | `**fakeredis**`** puro** | Probamos la caché contra una implementación real de Redis (in-memory) — captura semántica de TTL, atomicidad de `setex`, eficiencia del key encoding. |
| `test_estimate_stream.py` | `**app.dependency_overrides[get_llm_wrapper]**` con un `_StubWrapper` | El endpoint usa `Depends(get_llm_wrapper)`. FastAPI nos da la API oficial para inyectar stubs sin tocar imports. Más limpio que monkeypatch para tests de endpoints. |
> **Lección:** **el nivel al que mock-eas debe coincidir con lo que estás testando.** Si testeas la integración (router → endpoint), mock al borde más externo. Si testeas una unidad concreta (cache.set), no mock-ees nada — usa fakeredis. Si testeas un endpoint, usa `dependency_overrides`. Mezclarlos genera tests frágiles.

### 10.3 — Qué cubren los tests nuevos

```bash
uv run pytest -q
# 35 passed
```
| Fichero | Qué pin (qué bloquean si se rompe) |
|---|---|
| `tests/test_cache.py` (5 tests) | Clave determinística (mismo input → misma key), invalidación al cambiar cualquiera de los 5 campos, set/get/miss roundtrip, TTL aplicado. |
| `tests/test_llm_wrapper.py` (6 tests) | `complete()` cachea correctamente, segunda llamada con mismos inputs no llama al Router, `model_override` bypassea Router, `thinking_budget` se pasa a Anthropic con padding de `max_tokens` y se ignora para OpenAI, `complete_stream` emite chunks y luego cachea. |
| `tests/test_estimate_stream.py` (3 tests) | Endpoint emite `event: token` y `event: done`, **valida que un chunk multi-línea se serializa como múltiples **`**data:**` (regresión del bug 5.7), rechaza transcripciones < 50 chars con 422. |
Los tests de Sesión 2 (`test_estimate_endpoint.py`, `test_evaluation.py`, `test_examples_format.py`) **siguen pasando** sin cambios funcionales — sólo el monkeypatch cambió de `_call_openai` a `_invoke_llm`. Eso prueba que **la decisión de “respuesta aditiva, no breaking”** del Bloque 2 funcionó: los contratos viejos siguen vivos.


### 10.4 — Test que merece especial atención: el de la regresión

```python
def test_stream_endpoint_serialises_multiline_chunk_as_multiple_data_lines():
    multiline_chunk = "## Project summary\n\nThis is the body."
    stub = _StubWrapper(chunks=[multiline_chunk])
    ...
    assert "data: ## Project summary" in body
    assert "data: This is the body." in body
```
Este test no existe por casualidad. **Pin-ea el contrato del lado servidor**: un chunk con `\n` interno **debe** salir como múltiples `data:`. Si mañana alguien refactoriza el endpoint y rompe esa garantía (por ejemplo, escapando los `\n`), el test salta. Sin él, el bug del Bloque 5.7 podría volver silenciosamente y los clientes externos romperse.

> **Heurística:** “cuando arregles un bug, escribe el test que lo habría detectado”. Esos tests son los más valiosos de la suite — cada uno representa un fallo real, no una feature hipotética.

---


## Bloque 11 — Checklist de cierre


### 11.1 — El recap conceptual (≤2 min en aula)

Antes del checklist mecánico, **recapitular qué hemos construido y qué hemos aprendido** — son cosas distintas que conviene separar.

**Qué hemos construido (concreto):**

- Una capa `LLMWrapper` que abstrae OpenAI y Anthropic detrás de una API unificada con fallback.
- Una caché Redis exact-match con auto-invalidación implícita (el system prompt está en la clave).
- Un endpoint SSE para streaming, conforme al spec, consumible por cualquier cliente HTTP.
- Una UI Streamlit que es **cliente HTTP**, no segundo backend.
- Logs estructurados que un sistema de observabilidad puede ingerir.
- 13 tests nuevos que pin-ean el contrato.
**Qué hemos aprendido (transferible a otros proyectos):**

- **Diseñar el “seam” antes de añadir features.** `_invoke_llm` es un único punto de entrada al LLM; eso permite testear, cachear, instrumentar y cambiar de proveedor sin tocar la lógica de negocio.
- **Las claves de caché deben ser función pura del input al modelo.** Cualquier cosa que pueda cambiar la respuesta entra en la clave; nada más.
- **HTTP entre Streamlit y FastAPI no es overhead, es la frontera natural** que permite escalabilidad y tests.
- **Lee el spec de los transportes que consumas.** SSE multi-line `data:` y CRLF nos costaron dos bugs en directo. El spec lo decía desde el principio.
- **Logging estructurado convierte logs en datos.** El cambio mental de “imprimo strings” a “emito eventos con campos” abre observabilidad seria sin reescribir código.
- **Decisiones aditivas ganan a refactors agresivos.** Mantener Sesión 2 intacta (knobs, validation, schema rico) y añadir lo nuevo encima preservó los tests y los demos.

### 11.2 — Verificación mecánica

- [ ] `docker compose up --build` levanta app + Redis sin errores
- [ ] `POST /api/v1/estimate` devuelve `cache_hit`, `cost_usd`, `validation`
- [ ] Misma transcripción dos veces → segunda con `cache_hit: true`
- [ ] Cambiar `ACTIVE_OUTPUT_PROMPT` → siguiente request idéntica vuelve a ser `cache_hit: false`
- [ ] `POST /api/v1/estimate/stream` emite chunks SSE bien framed (CRLF) en `curl -N`
- [ ] `http://localhost:8000/static/sse_demo.html` funciona en navegador (con render markdown estructurado)
- [ ] `streamlit run streamlit_app.py` abre chat y stream pinta token a token con headings/tablas formándose
- [ ] Logs en consola (dev) muestran `model`, tokens, `cost_usd`, `latency_ms` legibles
- [ ] `APP_ENV=production` → logs en JSON parseable con `jq`
- [ ] Key OpenAI inválida → fallback a Anthropic en logs
- [ ] `redis-cli KEYS 'estimation:*'` muestra entradas con SHA-256
- [ ] `uv run pytest -q` → 35 verdes

---


## Resumen de archivos tocados

```plain text
NUEVOS
  estimator/app/services/cache.py
  estimator/app/services/llm_wrapper.py
  estimator/app/dependencies.py
  estimator/app/static/sse_demo.html
  estimator/streamlit_app.py
  estimator/tests/test_cache.py
  estimator/tests/test_llm_wrapper.py
  estimator/tests/test_estimate_stream.py
  guides/session-3-guide.md (este fichero)
  .gitignore (raíz del repo, ignora guides/)

MODIFICADOS
  estimator/pyproject.toml
  estimator/app/config.py
  estimator/app/main.py             (mount /static)
  estimator/app/services/llm_service.py    (delega al wrapper)
  estimator/app/routers/estimations.py     (+ /estimate/stream)
  estimator/app/schemas/estimation.py      (+ cache_hit, cost_usd, StreamEstimationRequest)
  estimator/docker-compose.yml             (servicio redis)
  estimator/.env y .env.example            (vars nuevas)
  estimator/tests/test_estimate_endpoint.py (mock _invoke_llm en lugar de _call_openai)
  estimator/README.md                      (sección Sesión 3)
```
> **Próxima sesión:** migración de CAG → RAG. La caché y el wrapper se quedan tal cual; sólo cambia `app/context/examples.py` por una pipeline de retrieval que alimente `build_system_prompt`.
