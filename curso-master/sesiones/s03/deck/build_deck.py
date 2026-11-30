"""Genera el deck de la Sesión 3 (Wrappers de modelos y arquitectura de capas) de Julián Fernández.

Edición 2026-11 (martes 1/12/2026, TA Santiago Gallardo). Motor de la S2 (franjas «En el código» y «En los tests»,
fondo blanco y grupo de transparencia) sobre la plantilla de LIDR: portada (solo cambia el título), ROTI y «Gracias»
salen de la plantilla. Las Google Slides oficiales de la sesión no se pueden abrir con la cuenta personal: el deck
es propio. Rutas y líneas verificadas contra la rama session_03_live_local (worktree ai-engineering-s03, con las
cabeceras «Julián · Sesión 3»). Números de la ejecución en local del 30/11/2026 (../comandos/salidas/).

    python build_deck.py
    # → ../Sesion03-Julian-Fernandez.pdf
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("s02_deck", HERE.parent.parent / "s02" / "deck" / "build_deck.py")
s02 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s02)

base = s02.base
base.OUTPUT = HERE.parent / "Sesion03-Julian-Fernandez.pdf"
H, W = base.H, base.W


class Deck(s02.Deck):
    def footer(self, page: fitz.Page, section: str) -> None:
        band = fitz.Rect(0, H - 17, W, H)
        page.draw_rect(band, color=None, fill=(0.965, 0.96, 0.95))
        page.draw_line(band.tl, band.tr, color=(0.85, 0.83, 0.8), width=0.5)
        txt = (f'<div style="font-size:6.8pt;color:#6b655b">{section}'
               f'<span style="color:#9b958a"> &nbsp;&nbsp;|&nbsp;&nbsp; Julián Fernández · Sesión 3 · '
               f"Wrappers de modelos y arquitectura de capas · {len(self.doc)}</span></div>")
        page.insert_htmlbox(fitz.Rect(12, H - 14.5, W - 12, H - 2), txt, css=base.CSS)


def cover(d: Deck) -> None:
    d.doc.insert_pdf(d.tpl, from_page=0, to_page=0)
    page = d.doc[-1]
    page.add_redact_annot(fitz.Rect(48, 158, 470, 242), fill=False)
    page.add_redact_annot(fitz.Rect(48, 124, 330, 147), fill=False)
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE)
    for y, line in ((191, "Sesión 3: Wrappers de modelos"), (232, "y arquitectura de capas")):
        page.insert_text((51, y), line, fontname="hebo", fontsize=34.5, color=(1, 1, 1))
    page.insert_text((51, 141), "MÓDULO 2: Arquitecturas CAG", fontname="hebo", fontsize=15, color=(1, 1, 1))


# ===========================================================================
# Apertura
# ===========================================================================

def slide_ejercicio(d: Deck) -> None:
    p = d.new("El ejercicio previo: interfaz conversacional con Streamlit",
              "Lo que traéis hecho de casa · la clase parte de aquí", "Ejercicio previo")
    d.codigo(p, "La versión de clase: <code>estimator/streamlit_app.py</code> · <code>stream_estimation</code> (l. 39) · "
                "se lanza con <code>uv run streamlit run streamlit_app.py</code> → <code>localhost:8501</code>")
    d.box(p, (20, 64, 268, 340),
          '<div class="t">El objetivo</div>'
          "Añadir al proyecto de la Sesión 2 una interfaz de chat en Streamlit: pegar una transcripción y ver la "
          "estimación generándose en streaming, sin curl, Postman ni Swagger.<br/><br/>"
          '<div class="t">Las reglas</div><ul>'
          "<li>Un único fichero, <code>streamlit_app.py</code>.</li>"
          "<li>Reutilizar la lógica de llamada del proyecto.</li>"
          "<li>La API key fuera del código (<code>.env</code> o <code>st.secrets</code>).</li>"
          "<li>El wrapper, la caché y los logs son de hoy, no del ejercicio.</li></ul>", kind="mint")
    d.box(p, (280, 64, 700, 340),
          "<table><tr><th>Nivel</th><th>Qué había que implementar</th><th>Dónde está en la rama de clase</th></tr>"
          "<tr><td>1 · obligatorio</td><td>Chat básico: <code>st.chat_message</code> + <code>st.chat_input</code> y el "
          "historial en <code>st.session_state</code></td><td><code>streamlit_app.py</code> · l. 80-105</td></tr>"
          "<tr><td>2</td><td>Streaming: la estimación «escribiéndose» con <code>st.write_stream</code> o un "
          "placeholder</td><td><code>streamlit_app.py</code> · <code>stream_estimation</code> l. 39</td></tr>"
          "<tr><td>3 · opcional</td><td>Sidebar con el system prompt, los ejemplos CAG y las métricas (modelo, tokens, "
          "latencia)</td><td><code>streamlit_app.py</code> · <code>st.sidebar</code> l. 108</td></tr></table>"
          "<br/><span class='s'>Verificación: abre el chat, responde, la conversación persiste y la respuesta llega en "
          "streaming.</span>", kind="beige", role="table")


def slide_hoy(d: Deck) -> None:
    p = d.new("Hoy: de un endpoint frágil a un servicio con capas",
              "Una capa nueva entre el código y el modelo: caché, fallback, streaming y logs", "Apertura")
    d.codigo(p, "Todo vive en <code>estimator/app/services/</code> (<code>cache.py</code>, <code>llm_wrapper.py</code>) "
                "y <code>app/routers/estimations.py</code> · <b>Interfaz:</b> terminal, <code>/static/sse_demo.html</code> "
                "y Streamlit (<code>localhost:8501</code>)")
    bloques = [("1 · Feedback del ejercicio: Streamlit", "10'", "beige"), ("2 · Por qué esta capa", "10'", "beige"),
               ("3 · Settings y dependencias", "8'", "beige"), ("4 · La caché en Redis", "13'", "mint"),
               ("5 · El LLMWrapper con LiteLLM", "22'", "mint"), ("6 · Endpoint SSE", "13'", "lav"),
               ("7 · Streamlit como cliente", "8'", "lav"), ("8 · Logs estructurados", "5'", "lav"),
               ("9 · Demos cara a cara", "12'", "note"), ("10 · Tests y cierre", "9'", "beige")]
    for i, (t, m, k) in enumerate(bloques):
        col, row = i % 2, i // 2
        x, y = 24 + col * 340, 64 + row * 54
        d.box(p, (x, y, x + 332, y + 48), f"<b>{t}</b> &nbsp;<span class='s'>{m}</span>", kind=k, pad=6)


def slide_encaje(d: Deck) -> None:
    p = d.new("Para qué sirve hoy y dónde encaja", "Del CAG que funciona al CAG que aguanta en producción", "Apertura")
    d.codigo(p, "Hoy: <code>app/services/llm_wrapper.py</code> y <code>app/services/cache.py</code> · en la Sesión 4 el "
                "mismo wrapper gana <code>complete_structured</code> (Instructor) y llega <code>app/cache/semantic.py</code>")
    tramos = [("S1", "LLMs y setup", "Llamar a un modelo por API: parámetros y tokens", "beige"),
              ("S2", "Primeros pasos de CAG", "Contexto, prompt, parámetros y un score que mide", "beige"),
              ("S3 · HOY", "Wrappers de modelos", "Caché, fallback, streaming y logs en una capa", "note"),
              ("S4", "Productos IA avanzados", "Salida estructurada, guardrails y caché semántica", "lav"),
              ("S5", "Funcionalidades avanzadas", "Memoria, tier, evals y Actor-Critic-Boss", "lav")]
    for i, (n, t, s, k) in enumerate(tramos):
        x = 20 + i * 138
        d.box(p, (x, 64, x + 130, 168), f'<div class="t">{n}</div><b>{t}</b><br/><span class="s">{s}</span>',
              kind=k, pad=5)
        if i < 4:
            d.arrow(p, x + 131, 116, x + 137, 116)
    d.box(p, (20, 180, 360, 340),
          '<div class="t">El propósito de hoy</div><ul>'
          "<li>No pagar dos veces la misma estimación: caché exact-match en Redis.</li>"
          "<li>Que la caída de un proveedor no tumbe el servicio: fallback con LiteLLM.</li>"
          "<li>Que la espera no parezca un cuelgue: streaming con SSE.</li>"
          "<li>Saber qué pasó en cada llamada: logs como eventos.</li></ul>", kind="mint")
    d.box(p, (372, 180, 700, 340),
          '<div class="t">Por qué ahora</div>'
          "En la Sesión 2 todo dependía de una única llamada al SDK: si fallaba, 500; si se repetía, se pagaba otra "
          "vez; y el usuario esperaba 15 s mirando un spinner.<br/><br/>"
          "<b>Las preguntas del cierre de la S2 se responden hoy, en una sola capa.</b>", kind="lav")


# ===========================================================================
# Bloques 1-3
# ===========================================================================

def slide_feedback(d: Deck) -> None:
    p = d.new("Bloque 1 · ¿Cómo llamasteis al LLM desde Streamlit?", "No hay una respuesta absoluta, pero sí una "
              "para este proyecto", "Bloque 1")
    d.codigo(p, "<code>streamlit_app.py</code> · <code>stream_estimation</code> (l. 39) hace un <code>httpx.stream</code> "
                "(l. 47) contra el endpoint: <b>opción B</b>. No importa el SDK ni el system prompt")
    d.box(p, (24, 64, 696, 214),
          "<table><tr><th></th><th>Cómo lo hicisteis</th><th>Lo que pasa</th></tr>"
          "<tr><td><b>A</b></td><td>Importar <code>generate_estimation</code> y llamarlo en el proceso de Streamlit</td>"
          "<td>Dos procesos con el mismo código: <code>.env</code>, cliente y LLM duplicados</td></tr>"
          "<tr><td><b>B</b></td><td><code>httpx</code> o <code>requests</code> contra <code>/api/v1/estimate</code></td>"
          "<td>Streamlit es un <b>cliente HTTP</b>; la lógica vive en un solo sitio. <b>Es el patrón de hoy</b></td></tr>"
          "<tr><td><b>C</b></td><td><code>from openai import OpenAI</code> directamente en Streamlit</td>"
          "<td>Un segundo backend escondido: prompt, ejemplos y precios duplicados</td></tr></table>",
          kind="beige", role="table")
    d.box(p, (24, 222, 696, 340),
          '<div class="t">Trampas típicas</div><ul>'
          "<li>La API key en dos sitios (opciones A y C): síntoma de que la arquitectura pide un cambio.</li>"
          "<li>Streaming falso: recibir todo y pintarlo carácter a carácter es una animación, no streaming.</li>"
          "<li>El historial se pierde en cada rerun si falta <code>if \"messages\" not in st.session_state</code>.</li></ul>",
          kind="note")


def slide_capa(d: Deck) -> None:
    p = d.new("Bloque 2 · Por qué necesitamos esta capa", "Tres problemas de la Sesión 2 y una sola pieza nueva",
              "Bloque 2")
    d.codigo(p, "services/<b>llm_wrapper.py</b> · <code>LLMWrapper</code> (l. 71) · services/<b>cache.py</b> · "
                "<code>EstimationCache</code> (l. 29) · <code>generate_estimation</code> sigue orquestando "
                "(<code>llm_service.py</code> l. 203)")
    for i, (t, s) in enumerate([("Mono-proveedor", "Si OpenAI cae o se queda sin saldo: 500."),
                                ("Pago repetido", "La misma transcripción dos veces se paga dos veces."),
                                ("UX muda", "8-15 s con un spinner parece un cuelgue.")]):
        x = 24 + i * 226
        d.box(p, (x, 64, x + 216, 128), f'<div class="t">{t}</div>{s}', kind="peach", pad=5)
    d.code(p, (24, 140, 470, 340), """[cliente] ─▶ [FastAPI] ─▶ [LLMWrapper] ─▶ [LiteLLM Router]
                               │             principal | respaldo
                               ▼
                     [EstimationCache · Redis]""", label="La arquitectura de hoy")
    d.box(p, (482, 140, 696, 340),
          '<div class="t">Ficheros</div><ul>'
          "<li><b>nuevos:</b> <code>cache.py</code>, <code>llm_wrapper.py</code>, <code>dependencies.py</code>, "
          "<code>sse_demo.html</code>, <code>streamlit_app.py</code></li>"
          "<li><b>tocados:</b> <code>llm_service.py</code>, <code>estimations.py</code>, <code>estimation.py</code>, "
          "<code>docker-compose.yml</code>, <code>pyproject.toml</code></li></ul>", kind="beige")


def slide_settings(d: Deck) -> None:
    p = d.new("Bloque 3 · Settings y dependencias", "Cinco dependencias nuevas y siete variables", "Bloque 3")
    d.codigo(p, "<b>pyproject.toml</b> · l. 22-26 · <b>config.py</b> · <code>PRIMARY_MODEL</code> (l. 29), "
                "<code>REDIS_URL</code> y <code>CACHE_TTL</code> (l. 34-35), <code>validate_at_least_one_api_key</code> (l. 40)")
    d.box(p, (24, 64, 352, 340),
          '<div class="t">Dependencias</div><ul>'
          "<li><code>litellm</code>: un cliente para todos los proveedores, con Router y fallback.</li>"
          "<li><code>redis</code>: la caché.</li>"
          "<li><code>sse-starlette</code>: el streaming (FastAPI no trae SSE).</li>"
          "<li><code>streamlit</code> y <code>httpx</code>: la interfaz y su cliente HTTP.</li>"
          "<li>En desarrollo, <code>fakeredis</code> para los tests.</li></ul>", kind="mint")
    d.code(p, (368, 64, 696, 250), """PRIMARY_MODEL=gpt-4o-mini
FALLBACK_MODEL=claude-haiku-4-5-20251001
LLM_TIMEOUT=30
LLM_RETRIES=2
REDIS_URL=redis://localhost:6379
CACHE_TTL=86400
ESTIMATOR_API_BASE_URL=http://localhost:8000""", label=".env.example")
    d.box(p, (368, 258, 696, 340),
          "El validador se relaja: <b>basta con una clave</b>, porque el fallback puede ir a otro proveedor. Y sigue "
          "el <code>@lru_cache</code>: cambiar <code>.env</code> exige reiniciar.", kind="note")


# ===========================================================================
# Bloque 4 · caché
# ===========================================================================

def slide_cache(d: Deck) -> None:
    p = d.new("Bloque 4 · La caché exact-match", "Misma entrada exacta → misma respuesta, sin llamar al modelo",
              "Bloque 4", tests=True)
    d.codigo(p, "services/<b>cache.py</b> · <code>make_key</code> (l. 41): SHA-256 de un JSON con "
                "<code>sort_keys=True</code> · <code>get</code> (l. 62) · <code>set</code> con TTL (l. 74)")
    d.tests(p, "tests/<b>test_cache.py</b> · <code>test_make_key_changes_when_inputs_change</code> (l. 29) · "
               "<code>test_set_applies_ttl</code> (l. 60) · con <code>fakeredis</code>, sin Redis real")
    d.box(p, (24, 64, 696, 196),
          "<table><tr><th>#</th><th>Campo de la clave</th><th>Por qué está</th></tr>"
          "<tr><td>1</td><td><code>system_prompt</code> entero</td><td>Formato, nº de ejemplos y "
          "<code>ACTIVE_OUTPUT_PROMPT</code> viven dentro: si cambian, cambia la clave</td></tr>"
          "<tr><td>2</td><td><code>user_message</code></td><td>La transcripción, o los requisitos en two_phase</td></tr>"
          "<tr><td>3</td><td><code>model</code></td><td>Modelos distintos, respuestas distintas</td></tr>"
          "<tr><td>4</td><td><code>max_tokens</code></td><td>No servir una respuesta truncada como completa</td></tr>"
          "<tr><td>5</td><td><code>thinking_budget</code></td><td>Con razonamiento la respuesta cambia</td></tr></table>",
          kind="beige", role="table")
    d.box(p, (24, 204, 352, 304),
          '<div class="t">Exact-match, no semántica</div>Un carácter distinto es otra clave. La caché semántica '
          "(«se parece lo suficiente») llega en la Sesión 4.", kind="mint")
    d.box(p, (368, 204, 696, 304),
          '<div class="t">Si Redis cae</div>Se registra <code>cache_get_failed</code> y se sigue llamando al modelo: '
          "la caché nunca tumba el servicio.", kind="lav")


def slide_cache_demo(d: Deck) -> None:
    p = d.new("Bloque 9.1 · Miss y hit, medidos", "La transcripción de Acme Foods dos veces seguidas", "Bloque 4",
              tests=True)
    d.codigo(p, "services/<b>llm_wrapper.py</b> · <code>complete</code> (l. 120): <code>cache.get</code> → si hay, "
                "<code>cache_hit: True</code> y no se llama al modelo · <code>redis-cli KEYS 'estimation:*'</code>")
    d.tests(p, "tests/<b>test_llm_wrapper.py</b> · <code>test_complete_returns_normalised_dict_and_caches</code> (l. 55): "
               "la segunda llamada idéntica no toca el Router")
    d.box(p, (24, 64, 270, 300),
          '<div class="t">Primera petición</div><span class="huge">14,5 s</span><br/>'
          "<code>cache_hit: false</code><br/>9.492 tokens<br/><code>gpt-4o-mini</code>", kind="peach")
    d.box(p, (282, 64, 470, 300),
          '<div class="t">La misma, otra vez</div><span class="huge">0,0 s</span><br/>'
          "<code>cache_hit: true</code><br/>0 tokens nuevos", kind="mint")
    d.code(p, (482, 64, 696, 300), """$ redis-cli KEYS 'estimation:*'
estimation:041af0b2…

$ redis-cli TTL estimation:041af0b2…
604800

$ redis-cli FLUSHDB   # empezar
                     # de cero""", label="En Redis")


def slide_invalidacion(d: Deck) -> None:
    p = d.new("Bloque 9.2 · La caché se invalida sola", "Cambiar el prompt cambia la clave: sin borrar nada a mano",
              "Bloque 4", tests=True)
    d.codigo(p, "services/<b>llm_service.py</b> · <code>ACTIVE_OUTPUT_PROMPT</code> (l. 67) · el system prompt entero "
                "entra en <code>make_key</code> (<code>cache.py</code> l. 41)")
    d.tests(p, "tests/<b>test_cache.py</b> · <code>test_make_key_is_deterministic</code> (l. 18) y "
               "<code>test_make_key_changes_when_inputs_change</code> (l. 29)")
    pasos = [("1 · BASIC", "miss · 14,5 s", "peach"), ("2 · cambio a STRUCTURED y guardo", "miss · 8,5 s · clave nueva", "peach"),
             ("3 · vuelvo a BASIC", "hit · 0,04 s · la clave de antes seguía", "mint")]
    for i, (t, s, k) in enumerate(pasos):
        x = 24 + i * 226
        d.box(p, (x, 64, x + 216, 160), f'<div class="t">{t}</div>{s}', kind=k, pad=6)
        if i < 2:
            d.arrow(p, x + 217, 112, x + 225, 112)
    d.box(p, (24, 172, 696, 304),
          '<div class="t">Por qué funciona</div>Todos los mandos de la Sesión 2 (formato y número de ejemplos, '
          "preprocesado, prompt de salida) acaban <b>dentro del texto del system prompt</b>. Meterlo entero en la clave "
          "invalida la caché gratis: dos versiones del prompt conviven en Redis (2 claves) y cada una sirve sus "
          "propias respuestas.", kind="lav")


# ===========================================================================
# Bloque 5 · wrapper
# ===========================================================================

def slide_wrapper(d: Deck) -> None:
    p = d.new("Bloque 5 · El LLMWrapper: dos primitivas", "complete() para respuestas enteras, complete_stream() para "
              "token a token", "Bloque 5", tests=True)
    d.codigo(p, "services/<b>llm_wrapper.py</b> · <code>complete</code> (l. 120) · <code>complete_stream</code> (l. 189) · "
                "<code>_dispatch</code> (l. 303) · <b>dependencies.py</b> · <code>get_llm_wrapper</code> (l. 25)")
    d.tests(p, "tests/<b>test_llm_wrapper.py</b> · <code>test_complete_with_model_override_bypasses_router</code> (l. 89) "
               "· <code>test_complete_stream_yields_chunks_and_caches</code> (l. 135)")
    d.code(p, (24, 64, 400, 304), """complete():
  1. clave = make_key(prompt, mensaje, modelo…)
  2. cache.get(clave) → si hay: devolver
  3. _dispatch():
       sin model_override → Router (fallback)
       con model_override → litellm directo
  4. normalizar: texto, tokens, coste
  5. log llm_call_completed
  6. cache.set(clave, resultado)""", label="El flujo")
    d.box(p, (412, 64, 696, 304),
          '<div class="t">Lo que gana el resto del código</div><ul>'
          "<li><code>generate_estimation</code> no sabe si hubo caché ni qué proveedor respondió.</li>"
          "<li>Un único sitio para precios, reintentos y logs.</li>"
          "<li>El streaming pasa por la misma caché: un hit se repite en un único evento.</li></ul>", kind="mint")


def slide_router(d: Deck) -> None:
    p = d.new("Bloque 5 · El Router y el fallback: lo que pasó de verdad",
              "Principal y respaldo en el mismo grupo · ejecución del 30/11 con gpt-4o de respaldo", "Bloque 5")
    d.codigo(p, "services/<b>llm_wrapper.py</b> · <code>Router(model_list=…)</code> (l. 93): dos despliegues con el mismo "
                "<code>model_name=\"estimator\"</code> · <code>fallbacks=[{\"estimator\": [\"estimator\"]}]</code> (l. 112)")
    d.box(p, (24, 64, 352, 196),
          '<div class="t">1 · El Router reparte</div>4 peticiones normales: <b>3 respondió <code>gpt-4o</code></b> (el '
          "respaldo) y 1 <code>gpt-4o-mini</code>. En los logs: <code>llm_call_started model=gpt-4o-mini</code> → "
          "<code>llm_call_completed model=gpt-4o</code>.", kind="peach")
    d.box(p, (368, 64, 696, 196),
          '<div class="t">2 · El fallback no es fiable</div>Con el principal roto: <b>1 de 3 peticiones dio 500</b>. '
          "El fallback apunta al mismo grupo y puede volver a elegir el despliegue roto: «Error doing the fallback».",
          kind="peach")
    d.code(p, (24, 206, 400, 304), """# Lo que haría falta: dos grupos
model_list=[{"model_name": "primary", ...},
            {"model_name": "fallback", ...}]
fallbacks=[{"primary": ["fallback"]}]""", label="El arreglo")
    d.box(p, (412, 206, 696, 304),
          '<div class="t">La lección</div>Un fallback que no se prueba es un fallback que no existe. Y si comparten '
          "grupo, el «respaldo» se usa todo el rato, a precio de respaldo.", kind="note")


def slide_coste(d: Deck) -> None:
    p = d.new("Bloque 5 · El coste por llamada… sale siempre 0", "El test pasa y la producción no: un caso real",
              "Bloque 5", tests=True)
    d.codigo(p, "services/<b>llm_wrapper.py</b> · <code>MODEL_COSTS</code> (l. 42) conoce <code>gpt-4o-mini</code> · "
                "<code>_estimate_cost</code> (l. 51) recibe <code>gpt-4o-mini-2024-07-18</code> y no lo encuentra → 0,0")
    d.tests(p, "tests/<b>test_llm_wrapper.py</b> · <code>test_estimate_cost_uses_pricing_table</code> (l. 49) pasa porque "
               "prueba con <code>\"gpt-4o-mini\"</code>, no con el nombre que devuelve OpenAI")
    d.code(p, (24, 64, 400, 220), """llm_call_completed
  model=gpt-4o-mini-2024-07-18
  input_tokens=8493  output_tokens=999
  cost_usd=0.0""", label="Log real (30/11)")
    d.box(p, (412, 64, 696, 220),
          '<div class="t">Por qué</div>OpenAI responde con el modelo <b>con fecha</b>. La tabla de precios usa el '
          "nombre corto. Ninguna respuesta de la sesión trajo coste.", kind="peach")
    d.box(p, (24, 228, 696, 304),
          '<div class="t">Arreglo posible</div>Normalizar el nombre quitando la fecha (<code>-AAAA-MM-DD</code>) antes de '
          "buscar en <code>MODEL_COSTS</code>, y que el test use el nombre real que devuelve el proveedor.", kind="mint")


# ===========================================================================
# Bloques 6-8
# ===========================================================================

def slide_sse(d: Deck) -> None:
    p = d.new("Bloque 6 · Streaming con Server-Sent Events", "Primer token en 1,3 s en vez de esperar la respuesta "
              "entera", "Bloque 6", tests=True)
    d.codigo(p, "routers/<b>estimations.py</b> · <code>POST /estimate/stream</code> (l. 63) · "
                "<code>EventSourceResponse</code> · <code>loop.run_in_executor</code> (l. 97): el generador del LLM es "
                "bloqueante")
    d.tests(p, "tests/<b>test_estimate_stream.py</b> · <code>test_stream_endpoint_emits_token_and_done_events</code> "
               "(l. 41) · <code>…_serialises_multiline_chunk_as_multiple_data_lines</code> (l. 64)")
    d.code(p, (24, 64, 330, 304), """$ curl -N -X POST …/estimate/stream

event: token
data: ##

event: token
data:  B2B

event: token
data:  Admin
…
event: done
data: [DONE]""", label="El cable (texto plano)")
    d.box(p, (342, 64, 696, 180),
          "<table><tr><th>Transcripción corta</th><th>1er token</th><th>Total</th><th>Eventos</th></tr>"
          "<tr><td>miss</td><td>1,34 s</td><td>4,36 s</td><td>332</td></tr>"
          "<tr><td>hit (caché)</td><td>0,02 s</td><td>0,02 s</td><td>1</td></tr></table>",
          kind="beige", role="table")
    d.box(p, (342, 188, 696, 304),
          '<div class="t">Por qué SSE</div>Un solo sentido (servidor → cliente), sobre HTTP normal y legible con '
          "<code>curl -N</code>. Sin <code>-N</code>, curl acumula y parece que no llega nada.", kind="mint")


def slide_sse_html(d: Deck) -> None:
    p = d.new("Bloque 6 · El cliente HTML y la trampa del CRLF", "sse-starlette separa los eventos con \\r\\n\\r\\n",
              "Bloque 6")
    d.codigo(p, "<b>Interfaz:</b> <code>localhost:8000/static/sse_demo.html</code> · app/static/<b>sse_demo.html</b> · "
                "<code>buffer.split(/\\r?\\n\\r?\\n/)</code> · montado en <b>main.py</b> (l. 77)")
    d.image(p, (24, 64, 400, 340), "s03-sse-demo.png")
    d.box(p, (412, 64, 696, 340),
          '<div class="t">La trampa</div>El estándar SSE separa los eventos con una línea en blanco, y '
          "<code>sse-starlette</code> usa <code>\\r\\n</code>. Un parser que solo busca <code>\\n\\n</code> "
          "<b>nunca ve un evento completo</b> y la pantalla se queda vacía.<br/><br/>"
          "Diagnóstico: <code>curl … | xxd</code> enseña los <code>0d 0a</code>.<br/><br/>"
          "Arreglo: una expresión regular que acepte las dos.", kind="note")


def slide_streamlit(d: Deck) -> None:
    p = d.new("Bloque 7 · Streamlit como cliente HTTP", "Sin SDK del LLM, sin system prompt, sin API key",
              "Bloque 7")
    d.codigo(p, "<b>Interfaz:</b> <code>localhost:8501</code> · <b>streamlit_app.py</b> · <code>stream_estimation</code> "
                "(l. 39) · <code>httpx.stream</code> (l. 47) · se lanza fuera de Docker con "
                "<code>uv run streamlit run streamlit_app.py</code>")
    d.image(p, (24, 64, 420, 340), "s03-streamlit.png")
    d.box(p, (432, 64, 696, 340),
          '<div class="t">Lo que cambia respecto al ejercicio</div><ul>'
          "<li>Pasa de 80-100 líneas a un único POST al endpoint.</li>"
          "<li>Gana gratis caché, fallback y logs del backend.</li>"
          "<li>La sidebar enseña la configuración del servicio (modelos y TTL).</li>"
          "<li>Pinta con un placeholder + <code>st.markdown</code> para que las tablas se formen bien.</li></ul>",
          kind="mint")


def slide_logs(d: Deck) -> None:
    p = d.new("Bloque 8 · Logs como eventos, no como frases", "La misma petición, en producción: una línea JSON por "
              "evento", "Bloque 8")
    d.codigo(p, "<b>main.py</b> · <code>configure_logging</code> (l. 20): <code>JSONRenderer</code> en producción (l. 25), "
                "<code>ConsoleRenderer</code> en desarrollo (l. 27) · <code>APP_ENV=production</code>")
    d.code(p, (24, 64, 696, 250), """{"event": "cache_miss", "key_prefix": "estimation:9b38c326c5601", …}
{"event": "llm_call_started", "mode": "blocking", "model": "gpt-4o-mini", …}
{"event": "llm_call_completed", "model": "gpt-4o-2024-08-06", "provider": "openai",
 "input_tokens": 1492, "output_tokens": 307, "cost_usd": 0.0, "latency_ms": 3353, …}
{"event": "cache_stored", "key_prefix": "estimation:9b38c326c5601", "ttl": 604800, …}""",
           label="docker compose logs estimator (30/11)")
    d.box(p, (24, 258, 696, 340),
          '<div class="t">Lo que se lee en estas cuatro líneas</div>Hubo miss, se pidió <code>gpt-4o-mini</code> y '
          "respondió <code>gpt-4o</code> (el reparto del Router), y el coste no se calculó. Con logs como eventos, eso "
          "se filtra con <code>jq</code> o en Datadog en un segundo.", kind="note")


def slide_tests(d: Deck) -> None:
    p = d.new("Bloque 10 · Los tests de la sesión", "35 tests en menos de 2 s, sin OpenAI ni Redis reales",
              "Bloque 10")
    d.codigo(p, "<code>cd estimator</code> · <code>uv run pytest -v</code> · uno solo: "
                "<code>uv run pytest tests/test_cache.py::test_set_applies_ttl -v</code>")
    d.box(p, (24, 64, 696, 290),
          "<table><tr><th>Fichero</th><th>Tests</th><th>Qué comprueba</th><th>Bloque</th></tr>"
          "<tr><td><code>test_cache.py</code></td><td>5</td><td>Clave determinista; cambia con prompt o modelo; TTL "
          "(<code>fakeredis</code>)</td><td>4</td></tr>"
          "<tr><td><code>test_llm_wrapper.py</code></td><td>6</td><td>Miss → llamada y guardado; override sin Router; "
          "coste; thinking; streaming</td><td>5</td></tr>"
          "<tr><td><code>test_estimate_stream.py</code></td><td>3</td><td>Eventos token y done; líneas multilínea; 422 "
          "si la transcripción es corta</td><td>6</td></tr>"
          "<tr><td><code>test_estimate_endpoint.py</code></td><td>6</td><td>Los mandos de la Sesión 2, ahora a través del "
          "wrapper</td><td>2 → 5</td></tr>"
          "<tr><td>evaluación, ejemplos y health</td><td>15</td><td>Los de la Sesión 2, sin cambios</td><td>—</td></tr>"
          "</table>", kind="beige", role="table")
    d.box(p, (24, 298, 696, 340),
          "Lo que <b>no</b> cubren: el reparto del Router y el fallback real (el Router se sustituye por un falso) y el "
          "coste con el nombre de modelo que devuelve OpenAI.", kind="note", pad=5)


def slide_cierre(d: Deck) -> None:
    p = d.new("Cierre: lo que hay hoy y lo que viene en la Sesión 4", "La capa existe; ahora toca que la respuesta "
              "tenga forma", "Cierre")
    d.codigo(p, "Hoy: <code>app/services/llm_wrapper.py</code> · <code>cache.py</code> · <code>/estimate/stream</code> · "
                "<code>streamlit_app.py</code> · en la S4: <code>complete_structured</code> en el mismo wrapper y "
                "<code>app/cache/semantic.py</code>")
    d.box(p, (24, 64, 352, 340),
          '<div class="t">Lo que tenemos</div><ul>'
          "<li>Caché exact-match que se invalida sola.</li>"
          "<li>Un wrapper con fallback (que hay que arreglar para que sea fiable).</li>"
          "<li>Streaming SSE y un cliente Streamlit sin lógica de LLM.</li>"
          "<li>Logs como eventos, listos para producción.</li>"
          "<li>35 tests sin red.</li></ul>", kind="mint")
    d.box(p, (368, 64, 696, 340),
          '<div class="t">Sesión 4 · Productos IA avanzados</div><ul>'
          "<li><b>Salida estructurada</b> con validadores: que las horas sumen el total (lo que vimos fallar en la "
          "S2).</li>"
          "<li>Plantillas de prompt versionadas desde el backend.</li>"
          "<li>Guardrails de entrada y salida.</li>"
          "<li><b>Caché semántica</b>: «se parece lo suficiente», no solo «idéntico».</li></ul>", kind="lav")


PROPIAS = [slide_ejercicio, slide_hoy, slide_encaje, slide_feedback, slide_capa, slide_settings, slide_cache,
           slide_cache_demo, slide_invalidacion, slide_wrapper, slide_router, slide_coste, slide_sse, slide_sse_html,
           slide_streamlit, slide_logs, slide_tests, slide_cierre]


def build() -> None:
    d = Deck()
    cover(d)
    for s in PROPIAS:
        s(d)
    d.template(10)  # ROTI
    d.template(11)  # gracias
    d.save()


if __name__ == "__main__":
    build()
