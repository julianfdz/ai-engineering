# Sesión 03 — Wrappers de modelos y arquitectura de capas (contexto)

> Contexto para preparar la clase. Guion oficial: [guion-directo.md](guion-directo.md). Guion propio:
> [guion-julian.md](guion-julian.md).

- **Clase:** martes 1/12/2026, 17:30–19:30 · edición **AI Engineering 2026-11** · TA: Santiago Gallardo. Con este
  grupo Julián dio la S1 (17/11) y la S2 (24/11).
- **Ramas:** `session_3` (punto de partida) y `session_3_live` (estado final). Sin cero.
- **Grabación de referencia (Notion):** https://vimeo.com/1200048109/7aed218ca5
- **Diapos oficiales:** https://docs.google.com/presentation/d/1WPyi5AShZBb7QNjAGdUoTDRryTu0X95FK7H5VT7kTu8 —
  «Acceso denegado» con la cuenta personal (30/11). El deck es propio.

## 1. De qué va

Una capa nueva entre el código y el modelo, sin cambiar la orquestación de la S2:

1. **Caché exact-match en Redis** (`app/services/cache.py`): SHA-256 del system prompt entero + mensaje + modelo +
   `max_tokens` + `thinking_budget`. Se invalida sola al cambiar el prompt.
2. **LLMWrapper con LiteLLM** (`app/services/llm_wrapper.py`): `complete()` y `complete_stream()`, Router con modelo
   principal y de respaldo, coste por llamada, logs.
3. **Endpoint SSE** `POST /api/v1/estimate/stream` (`sse-starlette`) y un cliente HTML (`/static/sse_demo.html`).
4. **Streamlit como cliente HTTP** (`streamlit_app.py`), fuera de Docker.
5. **Logs estructurados**: consola en desarrollo, JSON por línea con `APP_ENV=production`.
6. **35 tests** con `fakeredis` y un Router falso.

## 1 bis. Ejercicio previo («Wrapper de interfaz conversacional», plataforma, entrega 30/11)

Añadir al proyecto de la S2 un `streamlit_app.py` con chat. Nivel 1 (obligatorio): `st.chat_message` +
`st.chat_input` + historial en `st.session_state`. Nivel 2: streaming token a token (`st.write_stream` o placeholder).
Nivel 3 (opcional): sidebar con el system prompt, los ejemplos CAG y métricas (modelo, tokens, latencia). La API key
en `.env` o `st.secrets`. El wrapper, la caché y los logs «los implementaremos juntos en la sesión».

## 2. Encaje

| # | Sesión | Relación |
|---|---|---|
| 01 | LLMs y setup (17/11, Julián) | Llamadas por API, parámetros, tokens |
| 02 | Primeros pasos de CAG (24/11, Julián) | El endpoint que hoy se envuelve; sus cuatro preguntas de cierre se responden hoy |
| **03** | **Wrappers de modelos** | **Hoy** |
| 04 | Productos IA avanzados (15/12, Julián) | El mismo wrapper gana `complete_structured` (Instructor) y llega `app/cache/semantic.py` |
| 05 | Funcionalidades avanzadas (otra persona en esta edición) | Memoria, tier, evals, Actor-Critic-Boss |

## 3. Montaje local (30/11/2026)

- Worktree `ai-engineering-fork-julian\ai-engineering-s03`, rama **`session_03_live_local`** (desde
  `origin/session_3_live`; commit `e0be80c` con las cabeceras y el override; subida).
- `cd estimator; docker compose -p aieng-s03live up -d --build` → `s03-estimator` (8000) y `s03-redis` (6379).
- `estimator/.env` (no se sube): clave de OpenAI, **`FALLBACK_MODEL=gpt-4o`** (no hay clave de Anthropic) y
  **`CACHE_TTL=604800`** (7 días, para que la caché precargada aguante hasta la clase).
- Tests en el host: `uv run pytest -v` → 35 passed.
- Streamlit: `uv run streamlit run streamlit_app.py` → `localhost:8501` (probado; capturas en `assets/s03-*.png`).
- Gasto de la preparación: unas 16 llamadas, ≈ 0,06 $ (varias acabaron en gpt-4o por el reparto del Router).

## 4. Diferencias con el guion de LIDR

| Guion | Lo que pasa de verdad (30/11) |
|---|---|
| `cache_hit: false, cost_usd: 0.0042` | **`cost_usd` siempre 0,0.** OpenAI devuelve el modelo con fecha (`gpt-4o-mini-2024-07-18`) y `MODEL_COSTS` solo tiene `gpt-4o-mini`. El test `test_estimate_cost_uses_pricing_table` pasa porque usa el nombre corto. |
| Miss → hit | Igual: 14,5 s → 0,0 s con la transcripción larga (9.492 tokens). |
| Auto-invalidación al cambiar `ACTIVE_OUTPUT_PROMPT` | Igual: STRUCTURED miss 8,5 s; de vuelta a BASIC hit 0,04 s (2 claves). |
| El Router usa el respaldo solo si falla el principal | **No:** los dos despliegues comparten `model_name="estimator"` y el Router reparte. 3 de 4 peticiones normales las respondió `gpt-4o`. En los logs: `llm_call_started model=gpt-4o-mini` → `llm_call_completed model=gpt-4o`. |
| Fallback en directo: clave de OpenAI inválida → responde Anthropic | Sin clave de Anthropic no se puede. Con `PRIMARY_MODEL=openai/gpt-4o-mini-no-existe`: **1 de 3 peticiones da 500** («Error doing the fallback»), porque el fallback apunta al mismo grupo y puede volver a elegir el despliegue roto. Con `gpt-4o-mini-no-existe` (sin prefijo) LiteLLM ni siquiera reconoce el proveedor y da 500 siempre. |
| SSE | Igual: primer token 1,34 s, total 4,36 s, 332 eventos; hit → 1 evento en 0,02 s. |
| `uv run pytest -q` → 34 / 35 passed | 35 passed. |
| Logs en producción | Igual, y además enseñan el reparto del Router y el coste a 0. |

## 5. Material

| Fichero | Qué es |
|---|---|
| `deck/build_deck.py` → `Sesion03-Julian-Fernandez.pdf` | 21 diapos con el motor de la S2: ejercicio previo, hoy, encaje, los 10 bloques con franjas de código y tests, dos diapos de «lo que pasó de verdad» (Router y coste) |
| `comandos/build_comandos.py` → `S03-comandos-y-salidas.pdf` | Para alumnos, con salidas reales y el test que lo comprueba |
| `comandos/salidas/` | Salidas del 30/11 (resúmenes y dos respuestas completas en JSON) |
| `guion-julian.md` / `guion-directo.md` | Guion propio / guion oficial |
