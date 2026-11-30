"""Genera S03-comandos-y-salidas.pdf: la guía de comandos de la Sesión 3 para los alumnos.

Mismo formato que las de la S2 y la S7. Salidas de la ejecución en local del 30/11/2026 sobre la rama session_3_live,
con gpt-4o-mini de modelo principal y gpt-4o de respaldo (carpeta salidas/: resúmenes .txt y respuestas .json).

    python build_comandos.py
"""

import html
import importlib.util
import json
import pathlib
import subprocess

AQUI = pathlib.Path(__file__).parent
SAL = AQUI / "salidas"
_spec = importlib.util.spec_from_file_location("s02c", AQUI.parent.parent / "s02" / "comandos" / "build_comandos.py")
s02c = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s02c)   # solo para reutilizar el CSS y el motor de Edge
CSS, EDGE = s02c.CSS, s02c.EDGE


def leer(nombre: str) -> str:
    return (SAL / nombre).read_text(encoding="utf-8-sig").strip("\n").rstrip()


def js(nombre: str) -> str:
    return json.dumps(json.loads(leer(nombre)), indent=2, ensure_ascii=False)


ITEMS = []


def h2(t):
    ITEMS.append(("h2", t))


def intro(t):
    ITEMS.append(("intro", t))


def paso(titulo, para, cmd, salida=None, leer_=None, diapo="", alt=None, test=None):
    ITEMS.append(("paso", dict(titulo=titulo, para=para, cmd=cmd.strip(), salida=salida, leer=leer_, diapo=diapo,
                               alt=alt, test=test)))


CURL = "curl -s localhost:8000/api/v1/estimate -H 'Content-Type: application/json'"
PS_TRANS = ('$TRANS = [IO.File]::ReadAllText("$PWD\\app\\fixtures\\long_transcription.txt")\n'
            '$body = @{transcription=$TRANS} | ConvertTo-Json\n'
            "Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/estimate `\n"
            "  -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body)) |\n"
            "  Select-Object model, cache_hit, cost_usd, latency_ms")

# ── 0 ───────────────────────────────────────────────────────────────────────
h2("0 · Preparar el entorno")
intro("Los comandos se lanzan desde la carpeta <code>estimator/</code>, en la rama <code>session_3_live</code>. El "
      "servicio y Redis corren en Docker; Streamlit y los tests, en el ordenador con <code>uv</code>. "
      "<b>Las peticiones a <code>/api/v1/estimate</code> llaman al modelo y consumen tokens</b>, salvo cuando la "
      "respuesta sale de la caché. Los tests no llaman a ningún modelo ni necesitan Redis.")
paso("Variables nuevas en .env",
     "La Sesión 3 añade el modelo principal y el de respaldo, el timeout y los reintentos, la URL de Redis, el TTL de "
     "la caché y la URL a la que llama Streamlit.",
     """cp .env.example .env        # rellenar OPENAI_API_KEY (y ANTHROPIC_API_KEY si se quiere el respaldo de Claude)
PRIMARY_MODEL=gpt-4o-mini
FALLBACK_MODEL=claude-haiku-4-5-20251001
LLM_TIMEOUT=30
LLM_RETRIES=2
REDIS_URL=redis://localhost:6379      # docker compose lo cambia a redis://redis:6379
CACHE_TTL=86400
ESTIMATOR_API_BASE_URL=http://localhost:8000""",
     None,
     "Cualquier cambio en <code>.env</code> exige recrear el contenedor: <code>get_settings()</code> está en caché "
     "(<code>@lru_cache</code>) y <code>--reload</code> no lo relee. Basta con <b>una</b> clave de API: el validador "
     "solo exige que haya al menos una.", diapo="7")
paso("Levantar el servicio y Redis",
     "Construye la imagen, arranca Redis con su healthcheck y después el servicio.",
     "docker compose up -d --build\ndocker compose ps\ncurl -s localhost:8000/health\ndocker compose exec redis redis-cli ping",
     leer("01_ps.txt") + "\n\n" + leer("02_health.txt") + "\n\n" + leer("03_redis_ping.txt"),
     "Los dos contenedores en <b>healthy</b> y Redis responde <code>PONG</code>. Los nombres de los contenedores pueden "
     "variar en cada equipo.",
     alt="docker compose up -d --build\ndocker compose ps\nInvoke-RestMethod http://localhost:8000/health\n"
         "docker compose exec redis redis-cli ping")

# ── 1 ───────────────────────────────────────────────────────────────────────
h2("1 · Los tests")
paso("uv run pytest -v",
     "35 tests: caché, wrapper, endpoint SSE y los de la Sesión 2. El Router de LiteLLM y Redis se sustituyen por "
     "falsos (<code>fakeredis</code>), así que se ejecutan en segundos y gratis.",
     "uv sync\nuv run pytest -v",
     "\n".join(l for l in leer("04_pytest.txt").splitlines()[9:] if l.strip()),
     "<ul><li><code>test_cache.py</code> (5): la clave es determinista y cambia con el prompt o el modelo; el TTL se "
     "aplica.</li><li><code>test_llm_wrapper.py</code> (6): miss → llamada y guardado; hit → sin llamada; "
     "<code>model_override</code> se salta el Router.</li><li><code>test_estimate_stream.py</code> (3): eventos "
     "<code>token</code> y <code>done</code>; 422 con una transcripción corta.</li></ul>",
     diapo="18", alt="uv sync\nuv run pytest -v")

# ── 2 ───────────────────────────────────────────────────────────────────────
h2("2 · La caché exact-match")
paso("Miss y hit",
     "La misma transcripción dos veces seguidas. La primera llama al modelo y guarda la respuesta en Redis; la segunda "
     "sale de Redis sin llamar a nadie.",
     f"""TRANS=$(jq -Rs . < app/fixtures/long_transcription.txt)
time {CURL} -d "{{\\"transcription\\":$TRANS}}" | jq '{{model, cache_hit, cost_usd, latency_ms}}'
time {CURL} -d "{{\\"transcription\\":$TRANS}}" | jq '{{model, cache_hit, cost_usd, latency_ms}}'""",
     "── primera ──\n" + js("05_miss.txt") + "\n\n── segunda ──\n" + js("06_hit.txt"),
     "<ul><li>De <b>14,5 s</b> a <b>0,0 s</b>, y de 9.492 tokens pagados a ninguno.</li>"
     "<li><code>cost_usd</code> sale 0,0 en las dos: OpenAI devuelve el modelo con fecha "
     "(<code>gpt-4o-mini-2024-07-18</code>) y la tabla de precios del wrapper solo conoce <code>gpt-4o-mini</code>. "
     "Es un fallo del cálculo de coste, no de la caché (diapo 13).</li></ul>",
     diapo="9", alt=PS_TRANS,
     test="uv run pytest tests/test_llm_wrapper.py::test_complete_returns_normalised_dict_and_caches -v")
paso("Mirar dentro de Redis",
     "Las claves son <code>estimation:</code> + el SHA-256 de la entrada. Cada una caduca con el TTL.",
     "docker compose exec redis redis-cli KEYS 'estimation:*'\ndocker compose exec redis redis-cli TTL <clave>\n"
     "docker compose exec redis redis-cli FLUSHDB          # borrar toda la caché",
     leer("07_redis.txt"),
     "El TTL de este ejemplo es de 7 días (<code>CACHE_TTL=604800</code> en el <code>.env</code> local); el valor por "
     "defecto es 86.400 s, un día.", diapo="9",
     test="uv run pytest tests/test_cache.py::test_set_applies_ttl -v")
paso("La caché se invalida sola",
     "Se cambia en <code>app/services/llm_service.py</code> la línea <code>ACTIVE_OUTPUT_PROMPT = PROMPT_OUTPUT_BASIC</code> "
     "por <code>PROMPT_OUTPUT_STRUCTURED</code>, se guarda, se repite la petición y después se deja como estaba.",
     f"""{CURL} -d "{{\\"transcription\\":$TRANS}}" | jq '{{cache_hit, latency_ms}}'   # con STRUCTURED
# ... volver a PROMPT_OUTPUT_BASIC y guardar ...
{CURL} -d "{{\\"transcription\\":$TRANS}}" | jq '{{cache_hit, latency_ms}}'   # con BASIC otra vez""",
     js("08_invalidacion.txt"),
     "Con el prompt nuevo, la clave cambia y hay <b>miss</b>. Al volver al prompt original, su clave sigue en Redis y "
     "hay <b>hit</b>. Todos los mandos de la Sesión 2 viven dentro del system prompt, y el system prompt entero entra "
     "en la clave: no hay que borrar nada a mano.", diapo="10",
     test="uv run pytest tests/test_cache.py::test_make_key_changes_when_inputs_change -v")

# ── 3 ───────────────────────────────────────────────────────────────────────
h2("3 · El Router de LiteLLM y el fallback")
paso("Quién responde de verdad",
     "Cuatro peticiones distintas con la transcripción corta, sin indicar modelo: todas pasan por el Router.",
     f"""for i in 1 2 3 4; do
  {CURL} -d "{{\\"transcription\\":\\"$(cat app/fixtures/short_transcription.txt) Prueba $i\\"}}" | jq -r .model
done""",
     js("11_router.txt"),
     "<b>Tres de cuatro las respondió <code>gpt-4o</code></b>, el modelo de respaldo (en esta ejecución "
     "<code>FALLBACK_MODEL=gpt-4o</code>). El Router tiene los dos despliegues bajo el mismo nombre "
     "(<code>model_name=\"estimator\"</code>) y los trata como intercambiables: reparte la carga entre ellos en vez de "
     "usar el respaldo solo cuando falla el principal. Se ve también en los logs: <code>llm_call_started "
     "model=gpt-4o-mini</code> seguido de <code>llm_call_completed model=gpt-4o</code>.", diapo="12")
paso("Forzar el fallback",
     "Se pone un modelo principal que no existe, se recrea el contenedor y se lanzan tres peticiones nuevas. Después "
     "se restaura <code>PRIMARY_MODEL</code>.",
     """# .env:  PRIMARY_MODEL=openai/gpt-4o-mini-no-existe
docker compose up -d --force-recreate estimator
for i in 1 2 3; do curl -s -o /dev/null -w "%{http_code}\\n" localhost:8000/api/v1/estimate \\
  -H 'Content-Type: application/json' -d "{\\"transcription\\":\\"...transcripción distinta $i...\\"}"; done
docker compose logs estimator | grep "Error doing the fallback\"""",
     js("12_fallback.txt") + "\n\n── logs ──\n" + leer("12_fallback_logs.txt")[:700],
     "<ul><li><b>Una de tres acaba en 500</b>; las otras dos responden con <code>gpt-4o</code>.</li>"
     "<li>El fallback está configurado como <code>fallbacks=[{\"estimator\": [\"estimator\"]}]</code>: apunta al mismo "
     "grupo, y el Router puede volver a elegir el despliegue roto («Error doing the fallback»).</li>"
     "<li>Para un fallback fiable, el principal y el respaldo van en grupos distintos: "
     "<code>fallbacks=[{\"primary\": [\"fallback\"]}]</code>.</li>"
     "<li>Con <code>ANTHROPIC_API_KEY</code>, el respaldo por defecto es <code>claude-haiku-4-5</code>; sin ella, el "
     "respaldo de Claude no puede responder.</li></ul>", diapo="12")

# ── 4 ───────────────────────────────────────────────────────────────────────
h2("4 · Streaming con SSE")
paso("POST /api/v1/estimate/stream",
     "La estimación llega token a token como eventos SSE. <code>-N</code> desactiva el búfer de curl; sin él parece "
     "que no llega nada.",
     """curl -N -X POST localhost:8000/api/v1/estimate/stream -H 'Content-Type: application/json' \\
  -d "{\\"transcription\\":$(jq -Rs . < app/fixtures/short_transcription.txt)}\"""",
     "\n".join([ln for ln in leer("09_stream_raw.txt").replace("\r", "").splitlines() if ln.strip()][:16])
     + "\n…\n\n── tiempos ──\n" + js("09_stream_tiempos.txt") +
     "\n\n── la misma petición otra vez (caché) ──\n" + js("10_stream_hit.txt"),
     "<ul><li>Cada fragmento es un evento <code>token</code>; al final llega <code>done</code> con "
     "<code>[DONE]</code>, y si algo falla, <code>error</code>.</li>"
     "<li>El primer token llega en <b>1,34 s</b> y la respuesta completa en 4,36 s: el usuario empieza a leer casi al "
     "momento.</li><li>Si la respuesta está en caché, llega entera en un único evento.</li>"
     "<li>sse-starlette separa los eventos con <code>\\r\\n\\r\\n</code>: un cliente que solo busque "
     "<code>\\n\\n</code> no verá ninguno.</li></ul>",
     diapo="14-15",
     alt='$t = [IO.File]::ReadAllText("$PWD\\app\\fixtures\\short_transcription.txt")\n'
         '[IO.File]::WriteAllText("$PWD\\body.json", (@{transcription=$t} | ConvertTo-Json))\n'
         'curl.exe -N -X POST http://localhost:8000/api/v1/estimate/stream -H "Content-Type: application/json" '
         '--data-binary "@body.json"',
     test="uv run pytest tests/test_estimate_stream.py -v")
paso("El cliente HTML y Streamlit",
     "Dos clientes del mismo endpoint. La página HTML lee el stream con <code>fetch</code>; Streamlit es un cliente HTTP "
     "en Python que se lanza fuera de Docker.",
     "# navegador:\nhttp://localhost:8000/static/sse_demo.html\n\n# Streamlit:\nuv run streamlit run streamlit_app.py"
     "      # → http://localhost:8501",
     None,
     "Streamlit no importa el SDK del LLM ni el system prompt: solo hace un POST al endpoint SSE y pinta los tokens. "
     "La caché, el fallback y los logs los pone el backend.", diapo="15-16")

# ── 5 ───────────────────────────────────────────────────────────────────────
h2("5 · Logs estructurados")
paso("APP_ENV=production",
     "En producción, structlog escribe una línea JSON por evento, lista para filtrar con <code>jq</code> o un servicio "
     "como Datadog.",
     """# .env:  APP_ENV=production
docker compose up -d --force-recreate estimator
curl -s localhost:8000/api/v1/estimate -H 'Content-Type: application/json' -d "{\\"transcription\\":$TRANS}" > /dev/null
docker compose logs estimator | grep '"event"' | tail -5""",
     leer("13_prod_logs.txt"),
     "<ul><li><code>cache_miss</code> → <code>llm_call_started</code> → <code>llm_call_completed</code> → "
     "<code>cache_stored</code>: la vida entera de una petición.</li>"
     "<li>Se pidió <code>gpt-4o-mini</code> y respondió <code>gpt-4o</code>: el reparto del Router, visible solo en los "
     "logs.</li><li>Para filtrar: <code>docker compose logs estimator | grep llm_call_completed | jq .cost_usd</code>."
     "</li></ul>", diapo="17")


def render() -> str:
    out = ["<!doctype html><html lang='es'><head><meta charset='utf-8'><title>S03 · comandos y salidas</title>"
           f"<style>{CSS}</style></head><body>",
           "<h1>Sesión 3 · Los comandos de la sesión y su salida</h1>",
           "<div class='sub'>Wrappers de modelos y arquitectura de capas · Máster en AI Engineering (LIDR). Cada comando "
           "que se usa en el directo, en orden: <b>para qué sirve</b>, <b>cómo se lanza</b>, la <b>salida real</b> "
           "(ejecutada en local el 30/11/2026 sobre la rama <code>session_3_live</code>, con <code>gpt-4o-mini</code> "
           "de principal y <code>gpt-4o</code> de respaldo), <b>cómo leerla</b> y el <b>test</b> que lo comprueba. "
           "La referencia «diapo N» indica dónde aparece en las diapositivas.</div>"]
    for kind, val in ITEMS:
        if kind == "h2":
            out.append(f"<h2>{html.escape(val)}</h2>")
        elif kind == "intro":
            out.append(f"<div class='intro'>{val}</div>")
        else:
            v = val
            diapo = f"<span class='diapo'>diapo {v['diapo']}</span>" if v["diapo"] else ""
            out.append(f"<div class='paso'><div class='cab'><div class='tit'>{html.escape(v['titulo'])}</div>"
                       f"{diapo}</div><div class='para'><b>Para qué sirve.</b> {v['para']}</div>")
            out.append(f"<div class='lab'>Comando</div><pre class='cmd'>{html.escape(v['cmd'])}</pre>")
            if v["alt"]:
                out.append(f"<div class='lab'>En PowerShell</div><pre class='alt'>{html.escape(v['alt'])}</pre>")
            if v["salida"]:
                out.append(f"<div class='lab'>Salida</div><pre class='out'>{html.escape(v['salida'])}</pre>")
            if v["leer"]:
                out.append(f"<div class='leer'><b class='l'>Cómo leerla.</b> {v['leer']}</div>")
            if v["test"]:
                out.append(f"<div class='test'><b>Lo comprueba:</b> <code>{html.escape(v['test'])}</code></div>")
            out.append("</div>")
    out.append("</body></html>")
    return "".join(out)


if __name__ == "__main__":
    h = AQUI / "comandos-y-salidas-s03.html"
    h.write_text(render(), encoding="utf-8")
    pdf = AQUI.parent / "S03-comandos-y-salidas.pdf"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", h.as_uri()], check=True, capture_output=True)
    print("ok", pdf, pdf.stat().st_size)
