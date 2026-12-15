# Sesión 04 — Productos IA avanzados (contexto)

> Contexto para preparar la clase. Guion oficial: [guion-directo.md](guion-directo.md). Guion propio:
> [guion-julian.md](guion-julian.md).

- **Clase:** martes 15/12/2026, 17:30–19:30 · edición **AI Engineering 2026-11** · TA: Santiago Gallardo. Con este
  grupo Julián dio la S1 (17/11), la S2 (24/11) y la S3 (1/12); el 8/12 no hubo clase (festivo).
- **Ramas:** `session_4` (punto de partida = ejercicio previo resuelto) y `session_4_live` (estado final). Sin cero.
- **Grabación de referencia (Notion, edición 2026-05, mentor Antonio Pérez):** https://vimeo.com/1201926677/5ed4bbd955
- **Diapos oficiales:** https://docs.google.com/presentation/d/17-bV5ZjBN2We6Q9kUNLAUf5IF35SCbe498Nbm-k3HGw — sin
  acceso con la cuenta personal (15/12). El deck es propio.
- **Modalidad:** el código de los tres bloques nuevos ya está implementado; la clase es de **explicación** (abrir,
  señalar, demo), no de teclear.

## 1. De qué va

Cinco capas sobre el servicio de la S3; dos vienen del ejercicio previo y tres son de hoy:

1. **Formulario tipado** (ejercicio): `EstimationRequest` con `ProjectType`, `DetailLevel`, `OutputFormat`.
2. **Prompts versionados** (ejercicio): `app/prompts/estimation/v1/{system,user,examples}.j2` + `loader.py`.
3. **Datos estructurados con Instructor**: `EstimationResult` con dos `model_validator` (la suma de fases cuadra;
   confianza < 30 → «Out of scope:»), `LLMWrapper.complete_structured` (`max_retries=6`), `EstimationService` como
   orquestador de 8 pasos y endpoint delgado. El contrato pasa de `{text, prompt_version}` a
   `{result, prompt_version, cached}`; `/estimate/stream` desaparece.
4. **Guardrails**: entrada (`check_input`: Moderation de OpenAI con fail-open, 6 regex de inyección, PII email/IBAN/
   teléfono → 400 `{reason, message}`); salida (`enforce_scope_response`, política filter). Tres políticas de fallo:
   exception, fix·retry, filter.
5. **Caché semántica** con redisvl sobre **Redis Stack** (`redis/redis-stack:7.4.0-v0`, RedisInsight en 8001): bucket
   `prompt_version:project_type:detail_level:output_format` + embedding `text-embedding-3-small`, coseno ≥ 0.85, TTL,
   modo log-only.

Cliente Rails (`estimator-web`) ya adaptado: tabla de fases, insignia `cached`, aviso rojo por `GuardrailViolation`.

## 1 bis. Ejercicio previo («Del chat a la interfaz de producto», plataforma, entrega domingo 13/12)

Leído en training.lidr.co el 15/12. Punto de partida: el estimator de la S3 (chat en Streamlit, prompt como f-string).
Objetivo: llegar con un **formulario tipado** y el prompt en **plantillas Jinja2 versionadas**.

1. **Schemas y formulario:** `ProjectType`, `DetailLevel`, `OutputFormat`, `EstimationRequest` (descripción 20-2000
   car. en el enunciado; la rama de clase admite 80.000) y `EstimationResponse{text, prompt_version}`; en el cliente,
   `st.form` en vez del chat. La respuesta sigue siendo texto libre.
2. **Prompts y loader:** `app/prompts/estimation/v1/{system,user,examples}.j2` (system con condicionales por
   `output_format` y `detail_level`, `{% include %}` de los ejemplos) y `render_estimation_prompt(request,
   version="v1") -> (system, user)` con `StrictUndefined`, `trim_blocks`, `lstrip_blocks`.
3. **Endpoint:** acepta `EstimationRequest`, renderiza y manda `system` y `user` como mensajes separados.
4. **Tests del template** (3 como mínimo, en milisegundos, sin APIs): descripción dentro de `<project_description>`,
   palabra del formato solo con `phases_table`, asunciones por fase solo con `detailed`.
- **Bonus:** `v2/` con `?prompt_version=v2`, `reference_projects` opcional con `{% for %}`, log del render con hash.
- **Fuera del ejercicio (son del directo):** JSON estructurado, guardrails y caché semántica.
- **Entrega:** rama `pre-session-04` + README + captura, a Santiago dos días antes. Nota en el post: el enlace al repo
  da 404; el bueno es `LIDR-academy-temp/ai-engineering/tree/session_4`.

## 2. Encaje: las dos anteriores, esta y las dos siguientes

| # | Sesión | Propósito | Qué se ve, por encima |
|---|---|---|---|
| 02 | Primeros pasos de CAG (24/11, Julián) | Pasar de «llamar a un modelo» a un endpoint de estimación con contexto | Scaffolding FastAPI, contexto y ejemplos CAG, parámetros, un score que mide; ahí vimos que las horas del LLM no sumaban el total |
| 03 | Wrappers de modelos (1/12, Julián) | Que el servicio aguante: una capa entre el código y el modelo | `LLMWrapper` con LiteLLM (fallback), caché exacta en Redis, streaming SSE, Streamlit como cliente, logs estructurados |
| **04** | **Productos IA avanzados (15/12, hoy)** | **De chat a producto: entrada y salida fiables** | Formulario tipado y prompts Jinja2 (ejercicio); salida estructurada con Instructor + validadores; guardrails de entrada y salida; caché semántica con redisvl |
| 05 | Funcionalidades avanzadas (no está en el calendario de Julián para esta edición; la dio a la 2026-10 el 12/11) | Que el producto recuerde, se adapte y se evalúe | Memoria conversacional vs historial, contexto dinámico de fuentes externas, prompts por tier, evaluación con LLMs, patrón Actor-Critic-Boss |
| 06 | Fundamentos de data-driven AI (12/01, Julián) | Pasar a los datos propios (empieza el módulo 3) | Stress test del CAG, auditoría e inventario de datos, extracción multi-formato, limpieza, PII y GDPR en la ingesta |

**¿Se ve interfaz?** Sí, pero como «mini-cameo». Las demos van sobre todo con `curl` contra el servicio IA, para no
depender del stack. Tres interfaces:

- el **cliente Rails** de referencia (`localhost:3000`): formulario, tabla de fases, insignia `cached` y aviso rojo de
  guardrail;
- **Swagger** (`localhost:8000/docs`);
- **RedisInsight** (`localhost:8001`).

**¿Se ejecutan pruebas con comandos?** Sí:

- **Tests:** `pytest` de los validadores (bloque 2.5) y de los guardrails (bloque 3.7), 61 en total, sin red.
- **Demos con `curl`:** estimación estructurada, inyección, PII, caché semántica, umbral y log-only.

Todas las salidas reales están guardadas en `comandos/salidas/` y en el PDF de alumnos, y no se repiten.

## 3. Montaje local (15/12/2026)

- Worktree `ai-engineering-fork-julian\ai-engineering-s04`, rama **`session_04_live_local`** (desde
  `origin/session_4_live`; commits `3b83a13` cabeceras + override, `b662228` y `ff80cae` arreglo de redisvl).
- `docker compose -p aieng-s04live up -d --build` desde la raíz (el compose raíz incluye `estimator` y
  `estimator-web`) → `s04-estimator` (8000), `s04-redis` (6379 + RedisInsight 8001), `s04-estimator-web` (3000),
  `s04-web-postgres` (5432).
- `estimator/.env` (no se sube): clave de OpenAI, **sin clave de Anthropic** (la guía recomienda Claude Haiku de
  principal), `FALLBACK_MODEL=gpt-4o`, `CACHE_TTL` y `SEMANTIC_CACHE_TTL` a 7 días.
- `estimator-web/bin/*` pasados a LF (sin commitear).
- Tests dentro del contenedor (la imagen no trae pytest): `docker compose exec -u root estimator python -m ensurepip`
  + `pip install pytest pytest-asyncio fakeredis httpx` → **61 passed**.
- Las cabeceras no cambian el prompt pintado (misma huella SHA): en `system.j2` van como comentario `{#- … -#}`.

## 4. Diferencias con el guion de LIDR

| Guion | Lo que pasa de verdad (15/12) |
|---|---|
| `PRIMARY_MODEL=claude-haiku-4-5` recomendado | Usamos OpenAI (más barato, no hay clave de Anthropic): **gpt-4o** de principal. |
| Caché semántica: paráfrasis → `cached: true` | **Venía rota.** redisvl 0.35 (lo que instala `uv.lock`) no tiene `SearchIndex.set_client` → `semantic_cache_disabled` al arrancar y nunca acierta, sin error visible. Arreglado en la rama local (`from_dict(schema, redis_client=…)`, commit `ff80cae`). El mismo fallo está en las ramas de la S5, S6 y S7. |
| Paráfrasis similarity=0.91 | 0,898 con las frases A/A' del bloque 4.1 → acierto en 0,74 s (vs 5,35 s). Con umbral 0.99: 0,889 → miss. Log-only: `semantic_cache_hit_log_only` con 0,889. |
| App móvil → JSON con fases | gpt-4o devolvió **total 54 €** (fases 4+7+31+9+3) con un resumen de «54.500 EUR»: el validador acepta porque la suma cuadra. Coherencia ≠ plausibilidad. |
| gpt-4o-mini falla la aritmética, reintentos, quizá 502 | Con `detailed`, gpt-4o-mini **no estimó**: confianza 20, «Out of scope:», sin reintentos. |
| Inyección → 400 `prompt_injection` | Igual, pero tarda **~5 s**: primero se llama a Moderation de OpenAI (gratis). |
| PII email → 400 `pii` | Igual (0,5 s). También probados el teléfono y el IBAN. |
| Líneas citadas (`estimation.py:88`, `:97`…) | Desplazadas +9/+10 por las cabeceras: ver guion-julian.md. |
| `bin/rails test` → 31 runs | No ejecutado. |

Gasto de la preparación: 10 llamadas al LLM (1 con gpt-4o-mini) + embeddings ≈ **0,10 $**. Todo guardado en
`comandos/salidas/`; la caché (exacta y semántica, TTL 7 días) queda precargada para la clase.

## 5. Material

| Fichero | Qué es |
|---|---|
| `deck/build_deck.py` → `Sesion04-Julian-Fernandez.pdf` | 25 diapos: las 11 originales de LIDR intactas (portada con el nombre de Julián) y 14 nuestras detrás de la que amplían (ejercicio, encaje, código, tests, demos reales) |
| `historico-s04.html` | Las 7 respuestas de pago, para enseñarlas sin volver a llamar al modelo |
| `comandos/build_comandos.py` → `S04-comandos-y-salidas.pdf` | Para alumnos, con salidas reales y el test que lo comprueba |
| `comandos/salidas/` | Salidas del 15/12 (respuestas completas en JSON) |
| `guion-julian.md` / `guion-directo.md` | Guion propio / guion oficial |
