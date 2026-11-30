# Sesión 3 · Guion de Julián — Wrappers de modelos y arquitectura de capas

Martes 1/12/2026, 17:30–19:30 · edición **2026-11** · TA **Santiago Gallardo**. Con este grupo diste la S1 y la S2.
Deck: `Sesion03-Julian-Fernandez.pdf` (21 diapos). Alumnos: `S03-comandos-y-salidas.pdf`. **Abre los PDF en Chrome.**

Salidas reales del 30/11 en `comandos/salidas/`. **La caché está precargada** con las dos transcripciones
(`CACHE_TTL=604800` en el `.env` local): los curl y Streamlit con la corta o la larga salen gratis y al instante.

## Antes de empezar (17:15)

```powershell
cd "C:\Users\jferc\Documents\Bussines\BUHO\repo auxiliar\LIDR\ai-engineering-fork-julian\ai-engineering-s03\estimator"
$env:Path += ";C:\Program Files\Docker\Docker\resources\bin"
docker compose -p aieng-s03live up -d
docker compose -p aieng-s03live ps
curl.exe -s http://localhost:8000/health
docker compose -p aieng-s03live exec redis redis-cli KEYS 'estimation:*'
```

Terminal 2 (logs a la vista): `docker compose -p aieng-s03live logs -f estimator`

Terminal 1, variables:

```powershell
$TRANS = [IO.File]::ReadAllText("$PWD\app\fixtures\long_transcription.txt")
$SHORT = [IO.File]::ReadAllText("$PWD\app\fixtures\short_transcription.txt")
function est([string]$t = $TRANS) {
  $b = @{transcription = $t} | ConvertTo-Json
  $s = Measure-Command { $script:r = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/estimate `
    -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($b)) }
  $script:r | Select-Object model, cache_hit, cost_usd, latency_ms, @{n='segundos';e={[math]::Round($s.TotalSeconds,2)}}
}
```

---

## Diapo 1 · Portada — Diapo 2 · El ejercicio previo (3')

Streamlit en 3 niveles (chat, streaming, sidebar). Pregunta: ¿quién llegó a cada nivel?

## Diapo 3 · Hoy — Diapo 4 · Para qué sirve y dónde encaja (4')

Puente con la S2: «la semana pasada dejamos cuatro preguntas: ¿y si OpenAI cae?, ¿y si quiero verlo en directo?,
¿dónde están las estimaciones de hoy?, ¿cómo lo usa alguien sin curl? Hoy las respondemos en una sola capa».

## Diapo 5 · Bloque 1 · ¿Cómo llamasteis al LLM? (8')

A / B / C. La buena aquí es la B (cliente HTTP). Trampas: key duplicada, streaming falso, historial perdido.
VS Code: `streamlit_app.py:39` (`stream_estimation`).

## Diapo 6 · Bloque 2 · Por qué esta capa (8')

Tres problemas, una pieza. VS Code: `app/services/llm_wrapper.py:71` (`LLMWrapper`).

## Diapo 7 · Bloque 3 · Settings y dependencias (6')

VS Code: `pyproject.toml:22` y `app/config.py:29` / `:40` (basta con una clave). Recordar `@lru_cache`.

## Diapos 8-10 · Bloque 4 · La caché (15')

VS Code: `app/services/cache.py:41` (`make_key`, los 5 campos).

```powershell
est            # hit, ya está en caché (0,0 s)
docker compose -p aieng-s03live exec redis redis-cli KEYS 'estimation:*'
```

Para enseñar un **miss de verdad** (≈ 0,002 $, o ≈ 0,03 $ si el Router lo manda a gpt-4o): `est ($TRANS + " ")`
→ unos 15 s, y repetir lo mismo → hit. Salida guardada: 14,5 s → 0,0 s.

Auto-invalidación (diapo 10): en `app/services/llm_service.py:67` cambiar a `PROMPT_OUTPUT_STRUCTURED`, guardar,
`est` (miss, pagas ~0,002 $), volver a BASIC, guardar, `est` (hit). Guardado: 8,5 s miss → 0,04 s hit, 2 claves.

## Diapo 11 · Bloque 5 · El wrapper (8')

VS Code: `llm_wrapper.py:120` (`complete`), `:303` (`_dispatch`), `app/dependencies.py:25`.

## Diapo 12 · El Router y el fallback, de verdad (8')

VS Code: `llm_wrapper.py:93` (Router) y `:112` (`fallbacks`). Lo real: 3 de 4 peticiones a gpt-4o; con el principal
roto, 1 de 3 da 500. **No hace falta repetirlo en directo** (es aleatorio): enseña la diapo y, si quieres, los logs.

Si lo haces en directo: en `.env` poner `PRIMARY_MODEL=openai/gpt-4o-mini-no-existe`,
`docker compose -p aieng-s03live up -d --force-recreate estimator`, lanzar `est ($SHORT + " 1")`, `" 2"`, `" 3"`
y **restaurar** `PRIMARY_MODEL=gpt-4o-mini` + `--force-recreate`. No hay clave de Anthropic: el respaldo local es
`gpt-4o`.

## Diapo 13 · El coste sale 0 (4')

`llm_wrapper.py:42` (`MODEL_COSTS`) y `:51`. El test (`tests/test_llm_wrapper.py:49`) pasa con «gpt-4o-mini»; OpenAI
devuelve «gpt-4o-mini-2024-07-18». Buen momento para «el test pasa y la producción no».

## Diapos 14-15 · Bloque 6 · SSE (12')

VS Code: `app/routers/estimations.py:63` y `:97` (`run_in_executor`), `app/static/sse_demo.html:120` (el split CRLF).

```powershell
[IO.File]::WriteAllText("$PWD\body.json", (@{transcription = $SHORT} | ConvertTo-Json))
curl.exe -N -X POST http://localhost:8000/api/v1/estimate/stream -H "Content-Type: application/json" --data-binary "@body.json"
```

Está en caché → llega en un solo evento. Para ver el token a token: añadir un espacio a `$SHORT` (≈ 0,001 $).
Navegador: `http://localhost:8000/static/sse_demo.html`.

## Diapo 16 · Bloque 7 · Streamlit (6')

```powershell
cd "C:\Users\jferc\Documents\Bussines\BUHO\repo auxiliar\LIDR\ai-engineering-fork-julian\ai-engineering-s03\estimator"
uv run streamlit run streamlit_app.py
```

→ `http://localhost:8501`. Pegar la transcripción corta: sale de la caché al instante.

## Diapo 17 · Bloque 8 · Logs (5')

Enseñar `13_prod_logs.txt` (ya guardado) o en directo: `.env` → `APP_ENV=production`, `--force-recreate`, una
petición nueva, `docker compose -p aieng-s03live logs estimator | Select-String '"event"' | Select-Object -Last 5`, y
volver a `development`.

## Diapo 18 · Bloque 10 · Tests (4')

```powershell
uv run pytest -v
```

35 en menos de 2 s. Lo que no cubren: el reparto del Router y el coste real.

## Diapo 19 · Cierre y S4 — 20 ROTI — 21 Gracias

---

## Ficheros en VS Code (orden de clase)

```powershell
cd "C:\Users\jferc\Documents\Bussines\BUHO\repo auxiliar\LIDR\ai-engineering-fork-julian\ai-engineering-s03\estimator"
code . -g streamlit_app.py:39 -g app/services/llm_wrapper.py:71 -g pyproject.toml:22 -g app/config.py:29 -g app/services/cache.py:41 -g app/services/llm_service.py:67 -g app/dependencies.py:25 -g app/routers/estimations.py:63 -g app/schemas/estimation.py:106 -g app/static/sse_demo.html:120 -g app/main.py:20 -g docker-compose.yml:49 -g tests/test_cache.py:29 -g tests/test_llm_wrapper.py:49 -g tests/test_estimate_stream.py:41
```

Si `code` no abre ventana: `& "$env:LOCALAPPDATA\Programs\Microsoft VS Code\Code.exe" .` y repetir con `code -r`.

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| Docker no arranca (`.sock.stale`) | Matar procesos de Docker y renombrar a la vez `%LOCALAPPDATA%\Docker\run` y `%LOCALAPPDATA%\docker-secrets-engine`. |
| 500 «Error doing the fallback» | `PRIMARY_MODEL` roto en `.env`: restaurar `gpt-4o-mini` y `--force-recreate`. |
| `cache_hit` siempre false | Redis caído: `docker compose -p aieng-s03live ps`; el wrapper sigue sin caché (`cache_get_failed` en logs). |
| El stream no pinta nada en curl | Falta `-N`. |
| Streamlit no conecta | El estimator no está en `localhost:8000` o `ESTIMATOR_API_BASE_URL` apunta a otro sitio. |
| Cambié `.env` y no se nota | `docker compose -p aieng-s03live up -d --force-recreate estimator`. |
| Cuadrícula blanca en el PDF | Es Edge: abrir en Chrome. |

## Después de clase

```powershell
cd "C:\Users\jferc\Documents\Bussines\BUHO\repo auxiliar\LIDR\ai-engineering-fork-julian\ai-engineering-s03\estimator"
git status    # ACTIVE_OUTPUT_PROMPT en BASIC
docker compose -p aieng-s03live down
```
