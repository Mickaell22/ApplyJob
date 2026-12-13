# CLAUDE.md — ApplyJob Project Context

## Overview

ApplyJob automatiza postulaciones laborales. Pipeline: extraer ofertas → matchear contra perfil → generar cover letter con DeepSeek → postular en ATS via Playwright.

## Key Files

- `cli/main.py` — orquestador CLI del pipeline clasico (scrape → match → cover → send)
- `src/scraper.py` — extrae info de ofertas desde URLs (httpx + Playwright fallback)
- `src/matcher.py` — calcula % de compatibilidad oferta vs perfil
- `src/cover.py` — genera carta personalizada con DeepSeek Flash (via Anthropic SDK)
- `src/apply_ats.py` — auto-postulacion en ATS con Playwright; soporta Workable, Greenhouse, GetOnBrd (con sesion)
- `src/boards/` — PAQUETE (antes `boards.py` monolítico ~1600 líneas). API pública idéntica: `from src import boards; boards.discover_x()`. Submódulos: `_common.py` (headers, TECH_FILTER, filtros geo/junior/entry, `is_job_dead`, helpers HTTP), `remote_global.py` (GetOnBrd, Himalayas, WWR, 4DayWeek, RemoteFirstJobs, WorkingNomads, Remotive, Wellfound, Glovo, Hacker News), `linkedin.py` (guest, local, auth), `local.py` (Computrabajo, Multitrabajos), `apply_urls.py` (resolución URL ATS). `__init__.py` re-exporta todo (incl. privados como `_LOCATION_OK`)
- `src/letter_to_pdf.py` — convierte cartas .txt a PDF via python-docx + LibreOffice
- `src/sender.py` — envia carta por Gmail SMTP
- `src/inbox.py` — lector IMAP para boletines de ofertas
- `cli/run_batch.py` — batch: resuelve short URLs, scrapea con Playwright y genera cartas
- `cli/run_manual.py` — batch con descripciones manuales (cuando el scraping falla)
- `cli/run_discover.py` — pipeline de descubrimiento: descubre boards → filtra → match → **LISTA candidatas (0 API)** y vuelca JSON. Cartas opt-in con `--with-cover`
- `cli/gen_cover.py` — genera UNA carta on-demand tras revisar el link a mano (por `<url>`, `--desc`, o `--from-json <candidates.json> --pick <n>`). El ÚNICO script que gasta API por carta real. Antes de generar corre `src/evaluator.py` (Skip aborta; `--force`/`--no-eval` para saltar)
- `src/evaluator.py` — evaluación on-demand oferta vs perfil: reglas duras 0 API (senior, 3+ años, prohíbe IA, país incompatible) + DeepSeek puntúa 5 dimensiones y decide Apply/Consider/Research/Skip. SOLO se usa desde cli/gen_cover.py, NUNCA sobre el batch
- `profile/story_bank.md` — banco de historias STAR+Reflexión para entrevistas conductuales (AI interview Wellfound, HireVue/Paradox). GITIGNORED; tiene huecos `<completar: ...>` que llena el candidato
- `src/applied.py` — tracking compartido de URLs: `applied_urls.txt` (con carta/postuladas) + `output/seen_discovered.txt` (ya listadas, evita re-listar). Usado por `cli/run_discover.py` y `cli/gen_cover.py`
- `scripts/setup_gob_session.py` — guarda sesion GetOnBrd una vez (magic link); requerido para auto-apply en GetOnBrd
- `profile/cv.md` — perfil del candidato en español (stack, experiencia, skills). Lo consumen `matcher.load_profile()`, `cover.py` y `evaluator.py`. NO se genera desde `generate_cv.py`: se mantiene a mano, así que al tocar el CV hay que actualizar LOS DOS o el pipeline sigue vendiendo claims viejos (pasó el 2026-07-26 con WebRTC/Firebase). No existe un `cv_en.md`: las cartas en inglés salen de este mismo perfil
- `profile/cv_es.pdf` — CV en PDF formato Harvard (español); ruta en `CV_PATH` del .env
- `profile/cv_en.pdf` — CV en PDF formato Harvard (ingles); ruta en `CV_PATH_EN` del .env
- `profile/cv_es.docx` — fuente editable del CV ES (formato Harvard)
- `profile/cv_en.docx` — fuente editable del CV EN (formato Harvard)
- `profile/generate_cv.py` — script que genera los .docx desde cero (python-docx); correr para regenerar
- `output/cartas/` — cartas generadas (GITIGNORED: contienen datos de contacto reales/PII)
- `output/canonical_form_answers.txt` — respuestas reutilizables para formularios Canonical (GITIGNORED)
- `.gob_session.json` — sesion guardada de GetOnBrd para auto-apply (GITIGNORED)
- `scripts/setup_linkedin_session.py` — login manual en LinkedIn (browser visible) → guarda storage_state en `.linkedin_session.json`; requerido para el board `linkedin-auth`
- `.linkedin_session.json` — sesion LOGUEADA de LinkedIn para `discover_linkedin_auth` (GITIGNORED)
- `samples/` — boletines de ofertas guardados

## ATS Auto-Apply Module (`src/apply_ats.py`)

Usa Playwright headless Chromium para llenar formularios de postulacion.

**Plataformas soportadas:**
- Workable ✅ — Platzi, Canonical, Loft
- Greenhouse ✅ — Canonical (handler completo; pendiente test real)
- GetOnBrd ✅ — requiere sesion guardada via `scripts/setup_gob_session.py`; usa `apply_getonbrd()` con storage_state
- Teamtailor ❌ — Global66, Loft (PROBADO 2026-05-31: NO funciona; cookie wall + timeout en dry_run)
- Ashby 📋 — Addi (pendiente)
- Workday 📋 — Amadeus, Oracle, BBVA (pendiente; requiere crear cuenta/login, anti-bot)
- Sitios propios 📋 — Addi (custom, caso por caso)

**Funcionamiento:**
1. Navega a la URL de la oferta
2. Acepta cookies
3. Busca y clickea boton "Apply"
4. Llena campos (nombre, email, telefono, ubicacion, linkedin)
5. Sube CV en PDF
6. Pega cover letter en textarea
7. Click submit (dry_run=True para probar sin enviar)

**Modo dry_run:** `run(jobs_with_letters, dry_run=True)` — llena formulario pero NO hace submit.

**Candidate data:** El dict `CANDIDATE` se carga 100% desde `.env` (CANDIDATE_NAME, _PHONE, _LOCATION, _CITY, _COUNTRY, _LINKEDIN, _GITHUB, _WEBSITE + GMAIL_USER, CV_PATH, CV_PATH_EN). Sin PII hardcodeada en el repo. Fallbacks genéricos (no personales) si falta la var.

**Soporte bilingüe:** `run(jobs_with_letters, lang="en")` usa `CV_PATH_EN` (PDF EN) en lugar del PDF ES. Default `lang="es"`.

## CV / Profile

El perfil esta en `profile/cv.md`. `_extract_techs()` toma las secciones "Stack" y "Skills"
(encabezado anclado a inicio de linea), separa por comas y por `/` ("Django/DRF" → dos techs),
descarta parentesis y la linea de Idiomas. **53 techs** al 2026-07-26.

## Matcher

`matcher.score(job, cv)` → compara tech keywords contra titulo+descripcion de la oferta.
- `score` = (keywords matcheados / total keywords del CV) * 100 — solo informativo
- `fit` va por CANTIDAD de coincidencias, NO por %: >=6 alta, >=2 media, <2 baja (descartada).
  El % depende del tamaño del CV (ampliar el stack baja el % de la misma oferta), asi que
  usarlo de umbral se descalibra solo. Todos los `cli/*` descartan con `fit == "baja"`.
- El match es por limite de palabra: con substring puro "ci" matchea "efficient" y "java"
  matchea "javascript".
- Check: `.venv/bin/python3 tests/test_matcher.py`

## Cover Letter Generation

`cover.generate(job, cv, lang="es")` → usa DeepSeek Flash via Anthropic SDK.
- Prompt incluye: titulo oferta, empresa, descripcion, datos del candidato, perfil completo
- `lang="es"` (default) genera en español; `lang="en"` en ingles (para Canonical y ofertas en ingles)
- Output: carta profesional, sin emojis, <250 palabras, con datos de contacto reales
- Todos los datos del candidato (nombre, email, teléfono, linkedin, github, ubicacion) se extraen del `profile` dict o del `.env`. Sin fallbacks personales hardcodeados.
- **Prompt ordenado para cache de DeepSeek (2026-06-25):** lo CONSTANTE (reglas + datos candidato + perfil) va primero, la OFERTA variable (incl. `unknown_note`, que depende del job) al FINAL. DeepSeek cachea por prefijo común → cartas del mismo idioma reusan el prefijo (~80-90% menos input). NO meter nada dependiente del job en el bloque constante o se rompe el cache.

**OJO con ofertas que prohiben IA:** Canonical declara explicitamente que el uso de IA/contenido
generado descalifica la solicitud. Para esas, el candidato debe escribir carta y respuestas con
sus propias palabras (traducir el CV factual si es aceptable). No pegar texto generado por IA.

## .env Required

```
DEEPSEEK_API_KEY=sk-...
GMAIL_USER=tu-correo@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
CV_PATH=./profile/cv.pdf
CV_PATH_EN=./profile/cv_en.pdf

# Datos del candidato — usados en cartas (cover.py) y formularios ATS (apply_ats.py)
CANDIDATE_NAME=...
CANDIDATE_PHONE=...
CANDIDATE_LOCATION=...      # alternativa a CITY+COUNTRY
CANDIDATE_CITY=...
CANDIDATE_COUNTRY=...
CANDIDATE_LINKEDIN=...
CANDIDATE_GITHUB=...
CANDIDATE_WEBSITE=

# Región geográfica — controla filter_global_remote y filter_himalayas_location
# Opciones: LATAM (default), EUROPE, ASIA, USA, GLOBAL
CANDIDATE_REGION=LATAM

# GetOnBrd (opcional — default: .gob_session.json en raiz del proyecto)
GETONBRD_SESSION_PATH=./.gob_session.json

# LinkedIn autenticado (opcional — board linkedin-auth; ver scripts/setup_linkedin_session.py)
LINKEDIN_SESSION_PATH=./.linkedin_session.json
LINKEDIN_HEADLESS=1
```

## Discovery Pipeline (`cli/run_discover.py`)

Pipeline de descubrimiento multi-board → filtrado → match → **LISTA candidatas**. Postulacion MANUAL.

**Flujo de costo optimizado (refactor 2026-06-25):** descubrir ya NO genera cartas
por defecto (gastaba API en ~40 cartas/corrida cuando solo se usan 1-3). Ahora:
1. **Descubrir** (0 API): lista candidatas + vuelca `output/cartas/candidates_AAAA-MM-DD.json`.
2. **Revisar los links a mano** (lo hace el candidato).
3. **Generar carta on-demand** SOLO para la elegida: `cli/gen_cover.py`.

```bash
# 1) Descubrir y listar (0 API)
.venv/bin/python3 cli/run_discover.py --no-apply        # todos los boards (default)
.venv/bin/python3 cli/run_discover.py getonbrd          # un board (getonbrd|himalayas|
                                                    #   weworkremotely|4dayweek|
                                                    #   remotefirstjobs|workingnomads|
                                                    #   linkedin|linkedin-auth|hackernews|
                                                    #   linkedin-local|
                                                    #   computrabajo|multitrabajos)
.venv/bin/python3 cli/run_discover.py local             # los 3 boards del canal local
.venv/bin/python3 cli/run_discover.py --verify          # descarta ofertas expiradas (request extra c/u)
.venv/bin/python3 cli/run_discover.py --with-cover      # (opt-in) ademas genera cartas — gasta API

# 2) Generar carta on-demand tras revisar el link
.venv/bin/python3 cli/gen_cover.py https://url-de-la-oferta            # scrapea la URL
.venv/bin/python3 cli/gen_cover.py --from-json output/cartas/candidates_AAAA-MM-DD.json          # lista para elegir
.venv/bin/python3 cli/gen_cover.py --from-json output/cartas/candidates_AAAA-MM-DD.json --pick 3 # genera la #3
.venv/bin/python3 cli/gen_cover.py --desc "<texto oferta>" --title T --company C  # sin scraping
```

**Dedup entre corridas:** `cli/run_discover.py` salta URLs en `applied_urls.txt` (con
carta/postuladas) y en `output/seen_discovered.txt` (ya listadas antes) → cada
corrida muestra solo lo nuevo. `cli/gen_cover.py` marca `applied` al generar.

**Import lazy de `cover`:** `cli/run_discover.py`/`cli/run_batch.py` solo importan el SDK
de IA (`anthropic`) con `--with-cover`. La PC de descubrimiento puede listar sin
tener `anthropic` instalado.

**Boards activos:**
- GetOnBrd        — ~18 cartas/corrida (LATAM, API JSON, remoto real)
- Himalayas       — ~11 cartas/corrida (global, API JSON, filtro Entry+Mid nativo)
- We Work Remotely — RSS público, ~27 candidatas, jobs de calidad worldwide
- 4 Day Week      — API JSON, remote+entry/mid, ~25 candidatas por corrida
- Remote First Jobs — API JSON, entry/middle/intern, ~168 candidatas por corrida
- Working Nomads  — API JSON, 2 categorías, ~3-5 cartas/corrida
- LinkedIn        — jobs-guest endpoint (sin login), ~28-56 crudas/corrida → ~10 candidatas; rate-limit agresivo (sleep 4s/página)
- Hacker News     — hilo mensual "Who is hiring" (API Algolia), ~150 crudas → ~28 candidatas; parseo heurístico
- LinkedIn LOCAL  — canal local (país del candidato via CANDIDATE_COUNTRY), jobs-guest sin f_WT=2; ~15 crudas → ~9 candidatas Ecuador; `canal: local` en el JSON
- Computrabajo    — canal local, httpx+BS4 (server-rendered, sin anti-bot); ~22 crudas → ~7 candidatas; `COMPUTRABAJO_DOMAIN` en .env
- Multitrabajos   — canal local Ecuador (Bumeran), Playwright headless; ~40 crudas → ~11 candidatas (varias junior Guayaquil)
- Total tipico: 50-80 cartas/corrida (todos los boards)

**Filtros en cascada:**
1. Keywords tecnicas en titulo (`TECH_FILTER`) — incluye terminos en español
   (`desarrollo`, `programación`, `informática`, `sistemas`, `web`, `móvil`)
   ademas de los de ingles. Sin ellos las PASANTIAS locales no entran: el titulo
   tipico es "Pasante de Desarrollo (web y móvil)", que no contiene ninguna
   palabra en ingles ni `desarrollador`. El filtro va por AREA TECNICA, no por
   la palabra "pasante", asi "Pasante de Marketing" queda fuera sin lista negra.
   Check: `.venv/bin/python3 tests/test_tech_filter.py`
2. Sin senior/lead/architect/ssr en titulo (`_SENIOR_EXCLUDE`)
3. Sin "3+ años de experiencia" en descripcion (`_EXP_EXCLUDE`)
4. [Himalayas] `worldwide=true` en API + exclusion por URL de país (`_HIMALAYAS_URL_COUNTRY`)
5. [WWR/4DW/RFJ/WN] `filter_global_remote` — excluye paises incompatibles con `CANDIDATE_REGION`, marca ambiguos con `[!]`

**Jobs con [!] en location:** son ambiguos (ciudad en vez de pais) — revisarlos antes de postular.

**GetOnBrd session setup (una vez):**
```bash
.venv/bin/python3 scripts/setup_gob_session.py
```
Abre browser visible → ingresas email → GetOnBrd manda magic link → copiás la URL del link (clic derecho, NO abrirlo) → la pegás en la terminal → sesión guardada en `.gob_session.json`.
IMPORTANTE: el magic link debe abrirse dentro de Playwright (pegado en terminal), NO en el browser normal.

## `src/boards/` — Board Scrapers (paquete)

- `discover_getonbrd(remote_only, max_pages)` — API JSON (`/api/v0/categories/programming/jobs`); excluye IDs seniority 4=Senior y 5=Lead
- `discover_himalayas()` — API JSON pública (`/jobs/api?worldwide=true`); paginado, filtra Entry+Mid-level por seniority field, excluye país en URL; headers mínimos (sin Accept-Language → Cloudflare 403)
- `discover_weworkremotely()` — RSS XML (3 feeds: programming, full-stack, devops); campo `region` → location_required; título "Company: Job Title" → empresa+puesto
- `discover_4dayweek(max_pages)` — API JSON; params `work_arrangement=remote&level=entry,mid`; ~25 jobs/página; campo `locations[0].country` → location_required
- `discover_remotefirstjobs(max_pages)` — API JSON; 6 queries tech, 2 páginas/query; filtra seniority `entry_level/middle/intern`; campo `locations` → location_required
- `discover_workingnomads()` — API JSON (programming + devops-sysadmin); campo `location` → location_required
- `discover_linkedin(keywords, remote_only, max_pages, location)` — endpoint guest público `jobs-guest/jobs/api/seeMoreJobPostings/search` (SIN login); parsea tarjetas HTML (`base-card`); filtros nativos `f_WT=2` (remote) + `f_E=1,2` (Internship+Entry) + `f_TPR` (última semana); solo links `/jobs/view/` (evita duplicar con `/company/`); `description=""` (la scrapea el pipeline). OJO: rate-limit 429 → `sleep(4)` por página, `max_pages` bajo, headers realistas con `Accept-Language: en-US` obligatorio
- `discover_linkedin_local(max_pages)` — canal LOCAL: reusa `discover_linkedin()` con `location=CANDIDATE_COUNTRY` (fallback `CANDIDATE_LOCATION`), keywords en español (`_LINKEDIN_KEYWORDS_LOCAL`, incluyen `pasante desarrollo de software` / `practicante desarrollo` / `pasantia sistemas`) y SIN `f_WT=2`; marca `source="linkedin-local"` y `canal="local"`. OJO: usar las keywords por defecto (en ingles) aqui es un falso negativo silencioso — las vacantes del pais se publican en español, y el `f_E=1,2` de LinkedIn ya trae Internship pero nunca llega si la keyword no matchea. Los jobs `canal="local"` NO pasan por `filter_global_remote` ni por el check remoto del pipeline (presencial/híbrido en el país del candidato es válido). Board key en run_discover: `linkedin-local`
- `discover_linkedin_auth(keywords, remote_only, max_pages, location)` — LinkedIn LOGUEADO via Playwright + `storage_state` (`.linkedin_session.json`, generado por `scripts/setup_linkedin_session.py`). Logueado muestra MÁS ofertas que el guest y sin el 429 agresivo. Renderiza `jobs/search/` (SPA), scrollea para el lazy-load y parsea el DOM (`job-card-container`, heurístico → puede romperse si LinkedIn cambia el markup). Si no hay sesión guardada o caducó (redirect a `/login`/`/checkpoint`) devuelve lo acumulado con aviso. `headless` via `LINKEDIN_HEADLESS` (.env, default 1). `source="linkedin-auth"`, remoto-global (SÍ pasa por `filter_global_remote`). Board key: `linkedin-auth`. OJO: scrapear LinkedIn logueado va contra sus ToS → volumen bajo, sleep entre páginas, riesgo (bajo) de restricción de la cuenta personal
- `discover_computrabajo(max_pages)` — canal LOCAL; HTML server-rendered (httpx+BS4, sin anti-bot): `article.box_offer`, título en `a.js-o-link`, paginación `?p=N`; subdominio por país via `COMPUTRABAJO_DOMAIN` (.env, default ec). Descripción vacía → la scrapea el pipeline (detalle server-rendered, rápido)
- `discover_multitrabajos(max_pages)` — canal LOCAL (Ecuador, red Bumeran); API JSON tras Cloudflare (403 directo) y HTML SPA React → Playwright headless renderiza y se parsea el DOM con heurística de `stripped_strings` (saltar Nuevo/Publicado/Actualizado → título, empresa, "Ciudad, Provincia", modalidad, desc si >120c). Algunas tarjetas traen la descripción completa (evita scrapear el detalle, que es SPA)
- `is_job_dead(url)` — para `--verify` de run_discover: 404/410 o marcador de texto (`_DEAD_MARKERS` EN+ES) = muerta; si no se puede verificar asume viva. Las muertas NO se marcan como vistas (un falso positivo puede reaparecer)
- `discover_hackernews()` — API Algolia (sin anti-bot); busca hilo "Who is hiring" más reciente → trae `children` (cada comentario = una oferta) → parseo heurístico de la 1ª línea `Company | Role | Location | ...`; filtra por `remote` + `TECH_FILTER`; `description` = texto completo del comentario
- `discover_wellfound()` — Playwright headless=False + intercepción GraphQL; requiere `.wellfound_session.json`; DESHABILITADO por default (captcha frecuente + pocos resultados Ecuador)
- `filter_himalayas_location(jobs)` — passthrough (worldwide=true ya filtra en API)
- `discover_remotive()` — API JSON (actualmente limitada a ~28 jobs fijos en tier free)
- `discover_glovo(tech_only)` — Playwright en careers.glovoapp.com (0 resultados, pendiente fix)
- `filter_tech(jobs)` — keywords tecnicas en titulo
- `filter_junior(jobs)` — excluye senior/lead/ssr/etc en titulo
- `filter_entry_level(jobs)` — excluye si descripcion pide 3+ años
- `filter_global_remote(jobs)` — excluye ubicaciones incompatibles con `CANDIDATE_REGION`; agrega `location_warning` a los ambiguos
- `getonbrd_apply_url(url)` — retorna `{url}/applications/new`
- `resolve_apply_url(url)` — encuentra URL ATS externa via Playwright

## Current State (2026-06-16)

- CV bilingüe completo: `profile/cv.md` (ES) + `profile/cv_en.md` (EN) + PDFs en ambos idiomas.
- `cover.generate` soporta `lang="es"/"en"`. `apply_ats.run()` soporta `lang="en"` para subir CV EN.
- `src/letter_to_pdf.py` — genera PDFs de cartas desde .txt via python-docx + LibreOffice.
- `src/cover.py` actualizado (2026-06-06): reglas de honestidad en prompt ES+EN, lista de techs prohibidas, deteccion automatica de tech desconocida en descripcion, perfil completo sin truncado.
- Canonical x4 rechazadas (2026-06-03): Graduate Software Engineer / Software Engineer Python Cloud / Junior Software Developer Observability / Junior Ubuntu Software Engineer. Todas filtradas en primera ronda automatica. Reaplicar en 6 meses.
- `profile/getonboard_bio.txt` — textos del perfil GetOnBoard en ES+EN (gitignored).
- `profile/postulaciones.md` — tracker de postulaciones enviadas (gitignored).
- Decision de flujo (2026-06-06): `cli/run_discover.py --no-apply` para filtrar y generar cartas; postulaciones se envian MANUALMENTE. No usar auto-apply para envios reales.
- Restriccion del candidato: SOLO remoto-real (estudiante en Guayaquil, sin reubicacion).
- Postulaciones enviadas al 2026-06-09: 17 total (4 Canonical rechazadas, 13 activas). Las 3 de Bluelight Consulting via Himalayas recibieron confirmacion inmediata via Lever. Tritone Analytics tambien via GetOnBoard.
- `cli/clean_letters.py` — archiva cartas del dia en `output/cartas/archive/YYYY-MM-DD/`. Correr cada noche.
- Boards descartados: RemoteOK (paywall candidatos), Wellfound (DataDome+CF, scraping inviable + pocos resultados Ecuador), Jobicy (401), Torre.co (401), Arbeitnow (aleman), Remotive (28 jobs fijos), Jobgether (403), Authentic Jobs (RSS vacio), YC Work at a Startup (sin API publica).
- Patron Himalayas: muchos jobs "worldwide" tienen pais en la URL — filtro `_HIMALAYAS_URL_COUNTRY` los excluye.
- Boards agregados (2026-06-07): Working Nomads (API JSON, 39 raw), We Work Remotely (RSS, 73 raw), 4 Day Week (API JSON, 150 raw remote entry/mid), Remote First Jobs (API JSON, 425 raw entry/middle/intern). Total candidatas antes de match: ~220/corrida.
- `cli/run_batch.py` reescrito (2026-06-07): parsea boletin JuniorJobs (canal Telegram dominical), detecta banderas de pais, extrae empresa+titulo, corre mismo pipeline que cli/run_discover.py. Usar cada domingo con el texto del boletin.
- `_LOCATION_OK` regex: NO incluir "Remote" suelto — "Japan - Remote" lo matchea como falso positivo. Solo Worldwide/Anywhere/Global/Americas/LATAM/International.
- `filter_global_remote` bug corregido (2026-06-07): referencia a `_REMOTEOK_LOC_EXCLUDE` inexistente eliminada.
- Refactor (2026-06-12): eliminados todos los datos personales hardcodeados del repo. `cover.py`, `apply_ats.py` y `boards.py` ahora obtienen todo desde `.env`. Filtros geográficos configurables via `CANDIDATE_REGION` (LATAM/EUROPE/ASIA/USA/GLOBAL). Proyecto usable por cualquier candidato sin tocar el código fuente.
- Portafolio actualizado (2026-06-08): 5 proyectos nuevos en ES+EN — MotoVox (Flutter+C+WebRTC+FFI), Flores Eternas (Node.js+SRI Ecuador), Taller App (Node.js+React freelance), ApplyJob (Python+Playwright+AI), QR Shield (Python+Chrome Extension). GitHub links agregados a Centro Tia Glenda, EcuaInventario y Facturador.
- CV React (`lib/cv/content.ts`) actualizado (2026-06-08): bullet Flores Eternas en Freelance + MotoVox como 5to proyecto. PDFs ES/EN regenerados.
- GitHub limpiado (2026-06-08): READMEs y About descriptions en todos los repos publicos. TIER 1: TiaGlenda (prod), EcuaInventario, Facturador, SimuladorExamenes. TIER 2: MotoVox, TallerApp. TIER 3: qr-shield, mcp-context-server (3★), ApplyJob.
- Output files (gitignored): `output/sezzle_latam_answers.txt`, `output/monterail_pick_one_tool.txt`, `output/tritone_why.txt`, `output/tritone_why_en.txt`, `output/getonbrd_perfil_actualizado.txt`, `output/getonbrd_perfil_actualizado_en.txt`.
- Observacion del pipeline (2026-06-09): de 256 cartas generadas, la mayoria son senior/geo-restringidas (India, UK, US, LATAM especifico sin Ecuador). Los validos aplicados: Bluelight x3, Sezzle, Monterail, Tritone, EasyAudit AI, BC Tecnologia x3, Idealista, Designcafe. Pattern: Remote First Jobs genera muchos falsos positivos de seniority; revisar individualmente antes de postular.
- CV rehecho (2026-06-14): nuevo formato Harvard via python-docx. `profile/generate_cv.py` genera ES+EN .docx → convertir a PDF con LibreOffice. CVs en portafolio (`mickaell-portafolio/public/`) también actualizados. `CV_PATH`/`CV_PATH_EN` en .env apuntan a `cv_es.pdf`/`cv_en.pdf`.
- Sesion 2026-06-14: 11 postulaciones enviadas — Lazo, Ryz Labs, Linqia, Siena, vvd, POS+ (email), South Geeks, Espeo (6 semanas), Chief Rebel (email), Sticker Mule, Mindrift.
- Rechazos 2026-06-14: POS+ (Jordan Thaeler — "requires more experience"; vivió en Quito, recomendó Kushki para más adelante). Espeo (2026-06-16, otro candidato). Clerkie (2026-06-16, internship antiguo).
- Sezzle (2026-06-14): avanzó a Wonderlic assessment — completado. Resultado: Strong Problem-Solver + Highly Candid + Applied Work. Video proctoring: error en Google Form al subir, se reportó al equipo via formulario de contacto. **RECHAZADO 2026-06-19** (eligieron a otro candidato; mantienen CV en archivo para futuras vacantes).
- Para el futuro: **Kushki** (fintech Ecuador, recomendado por Jordan de POS+) — aplicar cuando haya más experiencia.
- Postulaciones activas al 2026-06-16: ~20 (Lazo, Ryz Labs, Linqia, Siena, vvd, South Geeks, Chief Rebel, Sticker Mule, Mindrift, Sezzle en proceso, + anteriores aún activas).
- Sesion 2026-06-21: revisado boletín JuniorJobs semanal — sin matches limpios para perfil Ecuador/junior/remoto-global (todo España-UE o LATAM country-locked sin Ecuador; las stack-fit eran Canonical, en cooldown hasta dic-2026). Sezzle RECHAZADO 2026-06-19 (tras Wonderlic). Postulaciones de esta semana aún pendientes de respuesta.
- Tech Holding Frontend Engineer WME (504): rechazado (2026-06-16) — llegó a entrevista AI pero no avanzó. Plataforma: Paradox/HireVue (AI interview). Candidato quiere practicar entrevistas AI antes de próximas rondas.
- Sesion 2026-06-22: 3 postulaciones enviadas — Hostinger (Full-Stack Node.js, WWR), TechBiz Global (Software Developer Security, RemoteFirstJobs), Quinncia Inc (Frontend Developer, Wellfound). TechBiz y Quinncia confirmadas mismo dia. Quinncia es la mejor: worldwide, full-time, huso EST (= Ecuador), $20-35k/anio. Respuestas guardadas en output/techbiz_answers.txt y output/quinncia_answers.txt.
- Rechazos 2026-06-22: Sweed (#20, AI Engineer) y Sticker Mule (#34, Software Engineer).
- Perfil Wellfound reconfigurado (2026-06-22): el candidato tenia Desired Salary en $500 (creyo que era mensual, el campo es ANUAL) — corregido a $24.000/anio. Cambiado a remote-only, bio/skills/preferencias actualizadas. Aprendizaje clave: un salario muy bajo descarta porque parece que el candidato no se valora. Textos en output/wellfound_profile.txt.
- PENDIENTE: grabar la AI interview de Wellfound (reutilizable, asincrona ~15 min, presenta al candidato PRIMERO a las empresas y se comparte en futuras aplicaciones). Ofrecer guia de prep STAR antes de grabarla.
- Boletin JuniorJobs (domingo) confirmado inutil para Ecuador-remoto: España/UE = exigen reubicacion/permiso UE (incluso roles "100% remoto" como Revolut Graduate 2027 que son hibridos con relocation a Poland/Portugal/Spain/UAE/UK + 3 dias oficina); LATAM = anclado a pais especifico (MX/CO/CL/AR/BR). Unico empleador global-remoto: Canonical (bloqueado hasta ~dic-2026 tras 4 rechazos + prohibe IA). NO correr el pipeline sobre las 256 ofertas (desperdicia API). Revolut Graduate 2027 (Python/Frontend): **CERRADO DEFINITIVAMENTE el 2026-07-28** — el candidato decidio NO reubicarse. Quedaba como el unico pendiente de reubicacion y era el mejor en papel (2:1 degree ≈ su 9.01/10; "graduating in 2025/2026/2027" = su 2027 exacto; "portfolio of coding projects or open-source" = 69 repos + MCP server 4★; la lista "What you'll need" NO pide ni una tecnologia, asi que Kafka/Airflow/K8s/GCP no bloqueaban; PLN 18.400 brutos/mes en Cracovia ≈ $4.600). Lo mato la reubicacion obligatoria (hibrido 3 dias oficina en Poland/Portugal/Spain/UAE/UK). **NO volver a proponerlo ni a el ni a ningun otro rol que exija mudarse de pais**: la restriccion es de vida, no de oferta. Filtrar por reubicacion ANTES de analizar el fit tecnico.
- Boards agregados (2026-06-25): **LinkedIn** (`discover_linkedin`, endpoint jobs-guest sin login) y **Hacker News** (`discover_hackernews`, hilo "Who is hiring" via API Algolia). Motivo: las fuentes previas se saturan de senior/geo-restringidos; el mejor match del finde (Unumbio) lo halló el candidato a mano en LinkedIn. Probados en seco: LinkedIn ~56 crudas→10 candidatas, HN ~152→28. Integrados en `cli/run_discover.py` (tuple `only_board` + bloques discover con `filter_global_remote`). LinkedIn: cuidado 429 (sleep 4s/página). HN: parseo heurístico (campos imperfectos, revisar `[!]`). Postulación sigue MANUAL.
- Sesion 2026-07-03 (ideas de career-ops, ver Downloads/career_ops_ideas.md): (1) **Canal LOCAL Ecuador** — decisión estratégica: el primer empleo ya no tiene que ser remoto-global; se corre canal local (Guayaquil/Ecuador, presencial/híbrido) en paralelo. Nuevo `discover_linkedin_local()` + board `linkedin-local`; jobs con `canal: local` en el JSON de candidatas, exentos de geo-filtro y del check remoto. Probado en vivo: 15 crudas → 9 candidatas Ecuador (ioet, Applaudo, Thoughtworks Quito...). (2) **`src/evaluator.py`**: reglas duras deterministas 0 API (hard_skip_reasons) + evaluación DeepSeek on-demand SOLO en cli/gen_cover.py (prompt ordenado para cache igual que cover.py; con razones duras NI SIQUIERA llama al LLM). Umbral junior: promedio < 3.0 → warning, no bloquea. La regla "cap nivel_fit si Semi Senior" del doc NO se implementó: `_SENIOR_EXCLUDE` ya fuerza Skip en esos títulos. Probado en vivo (ioet → Apply, 4.0/5). (3) **`profile/story_bank.md`** (gitignored): 8 historias STAR+Reflexión en borrador con huecos `<completar>`. (4) **Boards locales**: `discover_computrabajo` (httpx, sin anti-bot) y `discover_multitrabajos` (Playwright; API Bumeran tras Cloudflare). TECH_FILTER ganó `desarrollador|programador` (títulos en español). Probados end-to-end: 7 y 11 candidatas respectivamente, varias junior en Guayaquil. (5) **`--verify`**: `is_job_dead()` (404/410 + `_DEAD_MARKERS` EN/ES) opt-in por request extra/candidata; muertas no se marcan vistas. (6) Fix: `candidates_*.json` ahora MERGEA por URL entre corridas del mismo día (antes cada corrida sobrescribía y perdía las anteriores). NOTA: en la PC Kali se reconstruyó `profile/cv.md` desde `generate_cv.py` (fuente real) y se creó `.venv` mínimo (anthropic, httpx, bs4, dotenv).
- Refactor de costo API (2026-06-25): una corrida del 23-jun gastó $0.19 generando carta para CADA candidata (~40) cuando solo se usan 1-3. Dos fixes: (A) `cover.py` reordenado para cache de prefijo de DeepSeek (constante primero, oferta al final) → ~80-90% menos input; verificado `cache_read=896` en la otra PC. (B) **desacople descubrir↔generar**: `cli/run_discover.py` y `cli/run_batch.py` por defecto solo LISTAN (0 API) y vuelcan `candidates_*.json`; cartas opt-in con `--with-cover`. Nuevo `cli/gen_cover.py` genera UNA carta on-demand (`<url>`/`--desc`/`--from-json --pick`). Nuevo `src/applied.py` (tracking compartido: `applied_urls.txt` + `output/seen_discovered.txt`). Import de `cover` lazy → listar no requiere `anthropic`. `cli/run_manual.py` NO se tocó (ahí generar es el punto). Verificado en seco: HN lista 22 candidatas, 0 API, 0 cartas. PENDIENTE confirmar `cache_read` en vivo en la PC con `anthropic`.
- Board **LinkedIn autenticado** (2026-07-13): `discover_linkedin_auth` en `src/boards/linkedin.py` — scrapea LinkedIn LOGUEADO (muchas más ofertas que el guest y sin el 429). Sesión via `scripts/setup_linkedin_session.py` (login manual en browser visible → `storage_state` en `.linkedin_session.json`, gitignored). Board key `linkedin-auth`, remoto-global (pasa `filter_global_remote`). Env: `LINKEDIN_SESSION_PATH`, `LINKEDIN_HEADLESS` (default 1). Parseo del DOM logueado es heurístico/frágil (clases `job-card-container`). OJO ToS: va contra los Términos de LinkedIn → volumen bajo, sleep entre páginas, riesgo (bajo) de restricción de la cuenta personal. Sin sesión el board retorna [] con aviso (no rompe el barrido completo).
- CV actualizado (2026-07-25): datos nuevos volcados a `profile/generate_cv.py` (la FUENTE; los .docx/.pdf son derivados, nunca editarlos a mano) — carrera "Ingeniería en Software — 9no semestre (de 10)"; certificados Google/Coursera ahora "2026 – en progreso" con avance ("1 de 4 cursos (Foundations completado)" / "2 de 8 cursos"); fechas reales de experiencia: EcuaInventario Feb. 2026, Freelance Jul. 2025, práctica Nivelación Feb. 2026. Mismo cambio en ES y EN + `profile/cv.md`. FIX: `generate_cv.py` guardaba en `cv_harvard_es/en.docx` (nombres huérfanos que nadie consumía) → ahora escribe `cv_es.docx`/`cv_en.docx`, que son los que apuntan `CV_PATH`/`CV_PATH_EN`. Regenerar siempre: `.venv/bin/python3 profile/generate_cv.py` + `libreoffice --headless --convert-to pdf --outdir profile profile/cv_es.docx profile/cv_en.docx`. En la PC Kali hubo que instalar `python-docx` en el `.venv` (venv mínimo).
- Correcciones de CV (2026-07-25, tras `correcciones_cv.md`): promedio real **9.01/10** (44 materias, sem. 1–9); practicantado **Feb. 2026 – Jul. 2026**; se quitó el detalle de avance de los certificados Google ("1 de 4 cursos" restaba más de lo que sumaba); **Experiencia va ANTES de Educación** y se agregó un bloque **PERFIL** de 2 líneas al inicio; ApplyJob reencuadrado a lo técnico (agregación de 7 fuentes + matching semántico + caché de prefijo) porque nombrar "auto-postulación en Workable/Greenhouse" en un CV que se envía POR Workable/Greenhouse se lee como spam de aplicaciones.
- OJO — el candidato NO tiene CEH (2026-07-25): `correcciones_cv.md` daba por hecho una "certificación CEH reconocida por la industria". El documento real (`~/Desktop/Certificado Academia de Seguridad.pdf`) es un **curso gratuito de Ethical Hacking Red Team de 8 horas, Academia Hacker Mentor, marzo 2023**. El CEH de EC-Council es examen pagado con número verificable en su registro público. NUNCA escribir "CEH" en CV, cartas ni respuestas de formularios: es verificable y hunde el proceso. En el CV va con su nombre y duración reales, al final de Educación. Por lo mismo el bloque PERFIL dice "formación complementaria en ciberseguridad", no "(CEH)".
- Refactor de estructura (2026-07-13): (A) `boards.py` (monolito ~1600 líneas) → paquete `src/boards/` (`_common`, `remote_global`, `linkedin`, `local`, `apply_urls` + `__init__` que re-exporta). API pública IDÉNTICA (`boards.discover_x`, incl. privados `_LOCATION_OK`/`_EXP_EXCLUDE`/etc. usados por otros módulos) → run_discover y consumidores NO se tocaron. Split hecho troceando por rangos de línea (código verbatim), verificado con import + filtros dummy + corrida real de HN. (B) Scripts de la raíz movidos: `run_*`/`gen_cover`/`main`/`clean_letters` → `cli/`; `setup_*` → `scripts/`. En cada script el "ROOT" subió un nivel (`dirname(dirname(abspath(__file__)))`) para que `.env`, `output/`, `src/` y las sesiones sigan resolviendo a la raíz. Se corren desde la raíz: `.venv/bin/python3 cli/run_discover.py ...`. `main.py` ganó `sys.path.insert` de ROOT (antes dependía del cwd).
- Sesión 2026-07-26 (`git pull` de 2 commits hechos en la otra PC + 2 fixes): (A) los commits `9d862ad`/`1438588` corrigieron el CV tras inventariar 69 repos en código — MotoVox sin WebRTC (son sockets TCP crudos + broadcast UDP), QR Shield sin extensión Chrome (solo el motor FastAPI), EcuaInventario sin Firebase (dio contra la API REST), Tia Glenda ~130 componentes y en Flask (no "Python"), SimuladorPreguntas en Express 5 (no FastAPI), Taller App con Sequelize/PDFKit, + RestoVentas como proyecto y líneas de Testing y DevOps. (B) **Esas correcciones solo entraron en `generate_cv.py`; el `profile/cv.md` de la laptop quedó con los claims viejos** — y cv.md es lo que leen matcher/cover/evaluator, así que las cartas seguían prometiendo WebRTC y Firebase. En ksa SÍ estaba actualizado (y mejor: con inventario, gaps reales y proyectos extra), pero `profile/*.md` está gitignored y no viaja. Se copió el de ksa a la laptop. Lección: `cv.md` NO se genera desde `generate_cv.py` y NO viaja por git. (C) **Bug del matcher (preexistente, corregido)**: el regex de `_extract_list` buscaba `stack` sin anclar y matcheaba el "Desarrollador full**stack**" del bloque PERFIL, así que los "techs" del candidato eran las palabras de esa frase (`en`, `y`, `de`, `sistemas`) — todo el scoring del pipeline estaba corriendo sobre basura. Ahora el encabezado va anclado a inicio de línea (`^#{1,4}...$`), se separa por comas y `/`, y el match exige límite de palabra. De 34 tokens basura a 53 techs reales. Como el denominador creció, el `fit` pasó de umbrales en % a umbrales en cantidad de coincidencias. Verificado sobre `candidates_2026-07-13.json`: 1 alta / 14 media / 5 baja (las bajas son Rust/MySQL y títulos sin descripción). Check nuevo: `tests/test_matcher.py`.
- Sesión 2026-07-27 (barrido + pasantías + limpieza de automatismos): (A) **Automatismos ELIMINADOS a pedido del candidato**: el systemd *user timer* `applyjob-discover.timer` (corría `daily_digest.py --no-mail` todos los días a las 07:00, `Persistent=true` + jitter 120s) y el cron `tiktok-cats` de las 11:00. El crontab quedó VACÍO. Respaldos: `~/applyjob-timer.backup-2026-07-27/` (las dos units) y `~/crontab.backup-2026-07-27`. OJO para el futuro: el descubrimiento diario NO era cron sino systemd user timer — `crontab -l` no lo mostraba; buscar con `systemctl --user list-timers --all`. El cron de tiktok-cats además estaba roto de nacimiento: ruta con espacios SIN comillas, así que cron partía en `/home/.../Proyectos` y nunca ejecutaba el script. (B) **PASANTÍAS: dos falsos negativos silenciosos, corregidos.** (1) `TECH_FILTER` era casi todo inglés + `desarrollador|programador`; un título como "Pasante de Desarrollo (web y móvil)" no matcheaba NADA y el pipeline nunca lo veía — por eso Grupo Lucky (#58) hubo que encontrarlo a mano. Se agregaron `desarrollo|programación|informática|sistemas|web|móvil`; se filtra por ÁREA TÉCNICA, no por la palabra "pasante", así "Pasante de Marketing" sigue fuera sin lista negra. (2) `discover_linkedin_local` heredaba `_LINKEDIN_KEYWORDS` (en inglés: "python developer"…) y buscaba eso DENTRO de Ecuador; ahora usa `_LINKEDIN_KEYWORDS_LOCAL` en español con keywords de pasantía. El `f_E=1,2` de LinkedIn ya traía Internship, pero sin keyword que matcheara nunca llegaba. (C) Efecto colateral que cazó el propio check: al dejar entrar títulos en español, `_SENIOR_EXCLUDE` (solo inglés + `líder|jefe|experto`) dejaba pasar "Arquitecto de Sistemas" → se le agregó `arquitecto|gerente`. (D) Check nuevo: `tests/test_tech_filter.py` (11 pasantías que deben pasar / 5 no-técnicas que deben caer / 3 senior). (E) Decisión del candidato: el pipeline lista **solo pasantías PAGADAS**; las que no mencionan remuneración se descartan. Caso testigo del patrón a evitar: **Zetheta Algorithms** (LinkedIn, "América Latina remoto") — "we do NOT conduct any interview or assessment", pide construir un sistema enterprise completo en 2 meses y desplegarlo con "zero-cost cloud services", sin mención de sueldo: es trabajo gratis con etiqueta de pasantía. (F) Barrido del día: 308+61 procesadas → 56 listadas en `candidates_2026-07-27.json` (22 del timer de las 07:08 + 28 del barrido completo + 6 del canal local relanzado). Sin bullseye. ⚠️ **MixRank** reapareció como "Junior Software Engineer - Remote (Global)" y es la **#1 del tracker** (enviada 2026-06-25, sin rechazo) — sigue abierta, sirve para follow-up, NO para re-postular.

- Sesión 2026-08-02 (post #3 de LinkedIn + limpieza de claims públicos): preparando el post sobre ApplyJob se detectó que la vitrina pública lo vendía como **auto-postulador**, el framing que se decidió NO mostrar a reclutadores. Corregidos: `README.md` (descripción, diagrama del pipeline, árbol de arquitectura —mencionaba `src/boards.py`, `profile/cv_en.md` y `cv.pdf`, ninguno existe—, tabla de boards, sección ATS reencuadrada como "relleno asistido, opt-in", y la sección Compatibilidad que seguía documentando umbrales en % tras el cambio a cantidad); `mickaell-portafolio/lib/cv/content.ts` (ES+EN) y `content/projects/{es,en}/apply-job.mdx` (decían "Auto-apply: Playwright llena y envía formularios" y "genera 50-80 cartas por corrida", falso desde el refactor de jun-2026). **Claim FALSO en el CV corregido:** `profile/cv.md` y `profile/generate_cv.py` (ES+EN) decían **"matching semántico"**; el matcher es keyword literal con límite de palabra — no hay embeddings. También "7 fuentes" (hoy son 13) y "~80% menos tokens de entrada" por el caché, que es impreciso: **medido, el prefijo constante es el 75.4% del prompt** (6343 de 8413 chars; las descripciones se truncan a 2000 así que el sufijo es fijo) y no son menos tokens sino los mismos facturados como cache hit. CVs regenerados (generate_cv.py + LibreOffice) y PDFs del portafolio también (`npm run generate:cv`, que los arma desde `content.ts` con @react-pdf, NO desde generate_cv.py).

## Dos máquinas: ksa = producción, laptop Kali = desarrollo

El mismo repo vive en dos PCs con roles distintos, y confundirlos es la fuente de bugs
silenciosos (2026-07-26):

- **ksa** (`~/Escritorio/Proyectos MICKAELL/ApplyJob`, host `openclaw`) — es donde el
  candidato POSTULA. Ahí están los datos reales y es la fuente de verdad de todo lo
  personal: `profile/cv.md`, `postulaciones.md`, `inventario_tecnico.md`,
  `discrepancias_cv.md`, `applied_urls.txt` (77 líneas), `output/seen_discovered.txt`
  (1270 líneas), digests. Acceso: `sudo -u mickaell ssh ksa`.
- **laptop Kali** (`~/Desktop/Proyectos de MICKAELL/ApplyJob`) — solo DESARROLLO: se
  corrige código y funcionalidad. Su `seen_discovered.txt` (45 líneas) y su `cv.md` son
  copias de trabajo, NO el estado real. Nunca sincronizar en dirección laptop → ksa
  archivos de estado: pisaría el historial real de postulaciones.

**Código va laptop → GitHub → ksa** (`git pull` en ksa). **Datos personales NO viajan**:
todo `profile/*.md`, `applied_urls.txt` y `output/` está gitignored a propósito (PII).
Para probar el matcher contra el CV real hay que copiarlo a mano:

    sudo -u mickaell ssh ksa 'cat "$HOME/Escritorio/Proyectos MICKAELL/ApplyJob/profile/cv.md"' > profile/cv.md

Ojo: el `cv.md` de ksa tiene una sección `## Gaps reales` con lo que el candidato NO sabe
(AWS, Kafka, GraphQL...). `_extract_techs` solo lee `Stack`/`Skills`, así que no se cuela
al matcher — pero `cover.py`/`evaluator.py` reciben `full_text` completo, gaps incluidos.
Si algún día se renombra esa sección a algo con "skills" o "stack", el matcher creería que
domina justo lo que no sabe.

Había un cron diario en ksa (`0 7 * * *` → `check_inbox.sh`, lector IMAP): ELIMINADO el
2026-07-26 a pedido del candidato. Respaldo del crontab en `~/crontab.backup-2026-07-26`.

## Common Issues

- Scraper falla con short URLs (juniorjobs.short.gy) porque redirigen a JS-heavy ATS
- Solucion: resolver short URLs con httpx.head() primero, luego scrapear URL final con Playwright
- Matcher da scores bajos si la descripcion extraida no contiene keywords tecnicas
- Teamtailor tiene cookie wall que bloquea contenido → `apply_teamtailor` da Timeout/no encuentra boton (probado 2026-05-31, sigue roto)
- Workable requiere manejar firstname/lastname separados
- Muchas ofertas "100% remoto" son remoto DENTRO del pais (ej. Loft Brasil = CLT + portugués); verificar antes de aplicar
- Workday/Oracle exigen crear cuenta con login + verificación email → no automatizables de forma confiable
- Glovo Careers (careers.glovoapp.com) devuelve 0 resultados — React SPA, los links de ofertas no se encuentran con Playwright ni httpx
- GetOnBrd auto-apply requiere sesion activa en `.gob_session.json`. Magic link ES DE UN SOLO USO y expira en ~5 min. Flujo correcto: correr `scripts/setup_gob_session.py` → solicitar magic link → en el correo, clic derecho sobre el boton/link → "Copiar dirección" → pegarlo en la terminal del script. NO hacer clic en el link antes de pegarlo (invalida el link al abrirlo en el browser real).
- GetOnBrd formulario es de 3 pasos: step 1 (cover letter Trix + nivel inglés), step 2 (phone/linkedin/github/reason), step 3 (preview). El submit de cada paso usa fetch() con credentials:include porque el Stimulus controller bloquea form.submit() nativo. GetOnBrd auto-crea drafts al navegar a /applications/new; el fetch bypassea eso.
- GetOnBrd magic link puede pegarse directamente en `scripts/setup_gob_session.py` o ejecutar `python3 -c "..."` headless para autenticar sin browser visible (ver sesion 2026-06-05).
- LinkedIn jobs-guest: cada tarjeta trae 2 links (`/jobs/view/` el real + `/company/` el del logo). Filtrar solo `/jobs/view/` o se duplica cada oferta. El rate-limit 429 es agresivo: ir lento (`sleep 4s`/página, `max_pages` 2-3) y `Accept-Language: en-US` obligatorio o bloquea.
- Hacker News "Who is hiring": parseo heurístico de la 1ª línea del comentario (`Company | Role | Location | ...`); como el formato es libre, algunos `role`/`location` salen cruzados — `filter_junior`/`filter_role_noise` limpian downstream, pero revisar los `[!]` antes de postular.
- CV con la pasantía en Grupo Lucky (2026-11-22): entra primera en Experiencia (ES/EN) con 3 bullets públicos (calculador de décimos, reporte de asistencia O(1) y bitácora de compras, incidencias de producción del ERP: contar solo las de ERP en `apuntes/profile/incidencias.md`, no las marcadas "tooling"); la fuente de los bullets es `apuntes/profile/` (bitácora semanal). Nunca poner en el CV ni en material público la auditoría de seguridad del ERP (puerta trasera, path traversal): expone vulnerabilidades del empleador. Mismo cambio en `profile/cv.md`, que además deja de listar Angular como gap. **Regenerar en la PC NixOS:** no hay `.venv`, se usa `nix-shell -p "python3.withPackages (p: [p.python-docx p.python-dotenv])" --run 'python3 profile/generate_cv.py'`; y LibreOffice necesita **Carlito** (métrica de Calibri) o sustituye por DejaVu Serif sin avisar y el CV cambia de aspecto: `nix-build '<nixpkgs>' -A carlito -o <dir>/carlito` (con `-o`, no `--no-out-link`: sin ese enlace el GC de nix borra la fuente y LibreOffice vuelve a DejaVu), un `fonts.conf` que incluya `/etc/fonts/fonts.conf` + ese `share/fonts`, y `FONTCONFIG_FILE=<fonts.conf> soffice --headless --convert-to pdf ...`. Verificar con `pdffonts` (debe decir Carlito) y `pdfinfo` (2 páginas). `add_section`, `add_org_line` y `add_role_line` llevan `keep_with_next` para que un título no quede huérfano al pie de página. **En la PC Linux Mint** (la de `~/Escritorio/Proyectos MICKAELL`) el `.venv` ya trae python-docx y basta `soffice --headless --convert-to pdf`, pero Carlito NO venia instalada: se instalo el 2026-12-13 con `sudo -A apt-get install fonts-crosextra-carlito`. Verificar igual con `pdffonts`.
- `run_discover` carga el perfil con `profile.load()`, cuyo `_parse_techs` busca una lista FIJA de ~29 palabras y no ve .NET, SQL Server ni Dapper (27 techs con el cv.md actual): una oferta ".NET con SQL Server" quedaba en fit `baja` y se descartaba en el canal local. Por eso `cli/run_discover.py` sobreescribe `cv["techs"] = matcher._extract_techs(cv["raw"])` justo despues de cargar (70 techs, lee Stack+Skills). Si otro `cli/*` usa `profile.load()` para matchear, tiene el mismo hueco.
- Corrida diaria en el servidor (ksa/openclaw): `run_daily.sh` (raiz) corre `run_discover.py --no-apply`, loguea en `output/logs/run_<fecha>.log` y sube `candidates_<fecha>.json` con `rclone copy` al destino `APPLYJOB_DRIVE_DEST` del `.env` (ej. `gdrive:ApplyJob`). El remoto rclone usa scope `drive.file`: solo ve lo que el mismo crea, asi que la carpeta destino se crea con `rclone mkdir`, NO desde la web. Cron previsto: `0 7 * * *`.
- **Registro compartido de postulaciones (2026-12-13):** hoja de Google Sheets `postulaciones` en `gdrive:ApplyJob` (creada por rclone con `--drive-import-formats csv`, asi la sigue viendo con el scope `drive.file` aunque otros la editen). Columnas `fecha, empresa, puesto, url, donde (claude-code|duet), estado, nota`. La lee Claude Duet antes de recomendar y le agrega una fila cuando el candidato postula desde ahi (editar la hoja, NUNCA crear un archivo nuevo: rclone no lo veria). `run_daily.sh` la baja como CSV y `src/applied.py <csv>` suma sus URLs a `applied_urls.txt` para no re-listarlas. Desde Claude Code: al registrar una postulacion en `profile/postulaciones.md`, agregar tambien su fila a la hoja (conector de Google Sheets).
