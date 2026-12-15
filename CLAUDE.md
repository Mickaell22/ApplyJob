# CLAUDE.md — ApplyJob

## Que es (y que NO es)

ApplyJob **lista** ofertas: junta 13 fuentes, filtra (seniority, años, pais, stack) y
vuelca las candidatas del dia a un JSON, **sin gastar API**. **No postula**: la
postulacion es manual, a proposito. La carta se genera on-demand, solo para la oferta
elegida (`cli/gen_cover.py`, unico punto que gasta API).

Historia que explica el codigo: empezo como auto-postulador (Workable/Greenhouse/GetOnBrd
via Playwright, cartas para cada oferta, envio por Gmail). Todo eso se borro el
2026-12-13 (`apply_ats.py`, `sender.py`, `inbox.py`, `run_batch.py`, `main.py`...): el
candidato decidio postular a mano y ese framing no se muestra a reclutadores. Si hace
falta, esta en el historial de git (antes del commit de limpieza).

## Flujo

1. `cli/run_discover.py` → `output/cartas/candidates_AAAA-MM-DD.json` (0 API).
2. El candidato revisa los links.
3. `cli/gen_cover.py --from-json <json> --pick N` (o `<url>` / `--desc`) → evalua con
   `src/evaluator.py` (Skip aborta) y genera la carta con DeepSeek.
4. Postula a mano y lo registra (ver "Registro compartido").

En el servidor, `run_daily.sh` hace el paso 1 por cron a las 07:00 y sube el JSON a
Google Drive; Claude Duet lo lee a las 9:47.

## Archivos

- `cli/run_discover.py` — descubre → filtra → matchea → lista. Args: un board
  (`getonbrd|himalayas|weworkremotely|4dayweek|remotefirstjobs|workingnomads|remotive|
  linkedin|linkedin-auth|hackernews|linkedin-local|computrabajo|multitrabajos`), `local`
  (los 3 locales), `--verify` (descarta expiradas, 1 request extra c/u), `--no-remote`.
- `cli/gen_cover.py` — UNA carta on-demand; `--force` / `--no-eval`.
- `run_daily.sh` — corrida diaria + subida a Drive (rclone). Ruta tomada de su ubicacion.
- `src/boards/` — paquete: `_common` (headers, `TECH_FILTER`, filtros geo/junior,
  `is_job_dead`), `remote_global`, `linkedin`, `local`. `__init__` re-exporta todo,
  incluidos privados como `_LOCATION_OK`: `boards.discover_x()` es la API.
- `src/profile.py` — carga `profile/cv.md`; el stack sale de `matcher._extract_techs`.
- `src/matcher.py` — compatibilidad oferta vs perfil. `src/evaluator.py` — reglas duras
  0 API + puntaje DeepSeek (solo desde gen_cover). `src/cover.py` — carta (es/en).
- `src/applied.py` — `applied_urls.txt` (postuladas) + `output/seen_discovered.txt`
  (ya listadas) + `merge_csv` del registro compartido.
- `scripts/setup_linkedin_session.py` — login manual → `.linkedin_session.json`.
- `profile/generate_cv.py` — FUENTE del CV (ES/EN .docx); los .docx/.pdf son derivados.
- `tests/` — self-checks sin framework: `test_matcher.py`, `test_tech_filter.py`, `test_scraper.py`;
  `python3 src/applied.py` sin args corre el suyo.

## Datos privados (gitignored, NO viajan por git)

`profile/*.md` (cv.md, postulaciones.md, inventario_tecnico.md, discrepancias_cv.md),
`applied_urls.txt`, `output/`, `.env`, `.linkedin_session.json`. Son PII o estado.

- `profile/cv.md` lo leen matcher, cover y evaluator. **Se mantiene a mano**, no sale de
  `generate_cv.py`: al tocar el CV hay que actualizar los DOS, o el pipeline vende
  claims viejos o mide mal (paso el 2026-07-26 con WebRTC/Firebase y en dic-2026 con la
  pasantia: el cv.md de una PC no la tenia y las ofertas .NET salian con 3%).
- El stack se lee de las secciones `Stack` y `Skills` (encabezado anclado a inicio de
  linea). Si alguna vez la seccion `## Gaps reales` pasara a llamarse con "skills" o
  "stack", el matcher creeria que domina justo lo que no sabe.
- `output/`: `cartas/` (candidatas del dia), `logs/`, `postulaciones/` (respuestas de
  formularios por empresa). El contenido de LinkedIn NO va aqui: vive en
  `../marca-personal/linkedin/`.

## Registro compartido de postulaciones

Hoja de Google Sheets `postulaciones` en `gdrive:ApplyJob` (columnas `fecha, empresa,
puesto, url, donde (claude-code|duet), estado, nota`). Claude Duet la lee antes de
recomendar y le agrega una fila cuando el candidato postula desde ahi. `run_daily.sh` la
baja como CSV y suma sus URLs a `applied_urls.txt`. **Desde Claude Code, cada postulacion
va a `profile/postulaciones.md` Y como fila en la hoja.**

Gotcha: rclone usa el scope `drive.file` → solo ve archivos que el mismo creo. La hoja y
la carpeta se crearon con rclone (`--drive-import-formats csv`, `rclone mkdir`); otros
pueden EDITARLAS, pero un archivo nuevo creado por Duet o desde la web seria invisible.

## Matcher y filtros

- `fit` va por **cantidad** de coincidencias, no por %: >=6 alta, >=2 media, <2 baja
  (descartada). El % depende del tamaño del CV, asi que como umbral se descalibra solo.
- Match con limite de palabra: con substring puro "ci" matchea "efficient" y "java"
  matchea "javascript". `.NET` se extrae como `NET` y aun asi matchea "ASP.NET".
- Hubo dos lectores del stack: `profile._parse_techs` (lista fija de 29 palabras, sin
  .NET/SQL Server/Dapper) y `matcher._extract_techs`. El pipeline usaba el primero y veia
  27 tecnologias; se unificaron (2026-12-13) y ve ~70. No reintroducir una lista fija.
- Canal local con match bajo pero señal dev: se lista igual, salvo titulos de ventas.
- **Nivel objetivo (desde 2026-12-13): empleo remunerado de junior a mid.** Nada de
  pasantias, practicas ni trainee (`_INTERN_EXCLUDE`, aplicado en `filter_junior`);
  LinkedIn pide `f_E=2,3` (Entry+Associate, sin Internship); Remote First Jobs sin
  `intern`. "Mid-level"/"Intermedio" ya NO se descartan; semi senior/ssr si.
- Cascada: `TECH_FILTER` en titulo, por AREA tecnica (incluye español: `desarrollo`,
  `programación`, `sistemas`, `web`, `móvil`, `net`; no incluye palabras de nivel como
  "junior", que dejaban entrar "Contador Junior") → `filter_junior` (`_SENIOR_EXCLUDE`,
  con `arquitecto|gerente`, + `_INTERN_EXCLUDE`) → `_EXP_EXCLUDE` ("3+ años") → geo (`filter_global_remote`, con
  `CANDIDATE_REGION`; marca `[!]` los ambiguos). Los jobs `canal="local"` no pasan el
  geo-filtro ni el check remoto (presencial/hibrido en el pais es valido).
- `_LOCATION_OK`: no incluir "Remote" suelto ("Japan - Remote" lo matchearia).

## Cartas (DeepSeek via Anthropic SDK)

Prompt ordenado para el cache de prefijo: lo CONSTANTE (reglas + datos + perfil) primero,
la oferta al FINAL. No meter nada dependiente del job en el bloque constante. Datos del
candidato 100% desde `.env`, sin fallbacks personales. **Ofertas que prohiben IA**
(Canonical): el candidato escribe con sus palabras; no pegar texto generado.

## Fuentes: gotchas

- **LinkedIn guest**: cada tarjeta trae 2 links; usar solo `/jobs/view/`.
  Rate-limit 429 agresivo: `sleep 4s`/pagina, `max_pages` bajo, `Accept-Language: en-US`
  obligatorio.
- **LinkedIn local**: keywords en ESPAÑOL (`_LINKEDIN_KEYWORDS_LOCAL`, sin pasantias);
  las de ingles buscadas dentro de Ecuador dan falso negativo silencioso.
- **LinkedIn con sesion** (`linkedin-auth`): va contra sus ToS y usa la cuenta personal.
  Ritmo humano: 3 keywords al azar por corrida, 8-20 s entre paginas, 25-60 s entre
  busquedas, scroll irregular. Si aparece checkpoint: bajar a 2 keywords y 1 pagina.
  Parseo del DOM heuristico (`job-card-container`): se rompe si LinkedIn cambia markup.
  Sin tarjeta reconocible la empresa queda vacia (la completa el scrape del detalle):
  el fallback a `a.parent` llego a tomar la barra de busqueda como empresa.
- **Detalle de LinkedIn** (`src/scraper.py`): leer `.show-more-less-html__markup`, NO el
  `<main>`: trae ~2000 caracteres de formularios de login y, con el recorte, el "4+ years"
  quedaba afuera y el filtro de años no lo veia (dic-2026: 11 ofertas inutiles en un dia).
  `_EXP_EXCLUDE` cubre ingles ("4+ years of professional experience"); antes solo español.
- **Himalayas**: sin `Accept-Language` (Cloudflare 403); muchos "worldwide" tienen pais
  en la URL → `_HIMALAYAS_URL_COUNTRY`.
- **Hacker News**: parseo heuristico de la 1ra linea (`Company | Role | Location`);
  revisar los `[!]`.
- **Multitrabajos**: Playwright (API tras Cloudflare). Computrabajo: httpx, subdominio en
  `COMPUTRABAJO_DOMAIN`.
- **WWR "Anywhere in the World"** es etiqueta del board, no de la oferta (Airbnb,
  Pinterest...). Y "100% remoto" en empresas españolas suele ser remoto DENTRO de España
  ("contrato indefinido", convenio colectivo estatal). Eso lo filtra la revision humana.
- Descartadas por inviables: RemoteOK, Wellfound, Jobicy, Torre, Arbeitnow, Jobgether,
  Authentic Jobs, YC WaaS, Glovo. El boletin JuniorJobs rinde ~0 para Ecuador-remoto.

## Corrida diaria (servidor)

- Cron: `0 7 * * * "/home/mickaell/Escritorio/Proyectos MICKAELL/ApplyJob/run_daily.sh"`.
  **Comillas obligatorias**: con la ruta con espacios sin comillas, cron la corta y nunca
  ejecuta (le paso al cron viejo de tiktok-cats).
- rclone: remoto `gdrive`, scope `drive.file`, con client_id PROPIO (proyecto de Google
  Cloud en produccion): el client compartido de rclone da `rate_limit_exceeded`, y en
  estado "Prueba" el token vence cada 7 dias. `APPLYJOB_DRIVE_DEST` en `.env`.
- Sesion de LinkedIn caducada: `run_daily.sh` sube `AVISO_renovar_sesion_linkedin.txt` a
  Drive (y lo borra cuando vuelve a funcionar). Renovar con `scripts/setup_linkedin_session.py`.
- Si el servidor esta apagado a las 07:00, ese dia no corre. "Sin lista nueva hoy" es normal.

## Maquinas

- **ksa / openclaw** (Linux Mint, `~/Escritorio/Proyectos MICKAELL/ApplyJob`):
  PRODUCCION. Aqui postula, aqui estan los datos reales (cv.md, postulaciones.md,
  applied_urls, seen_discovered) y aqui corre el cron. Acceso remoto: `sudo -u mickaell ssh ksa`.
- **laptop Kali** (`~/Desktop/Proyectos de MICKAELL/ApplyJob`) y la **PC NixOS**:
  desarrollo. Sus archivos de estado son copias de trabajo; nunca sincronizar estado en
  direccion dev → ksa. Codigo: dev → GitHub → `git pull` en ksa.

## CV

Regenerar: `.venv/bin/python3 profile/generate_cv.py` y
`soffice --headless --convert-to pdf --outdir profile profile/cv_es.docx profile/cv_en.docx`.
Verificar con `pdffonts` (Carlito) y `pdfinfo` (2 paginas): sin Carlito LibreOffice
sustituye por otra fuente sin avisar. En Mint: `fonts-crosextra-carlito` (instalada). En
NixOS: `nix-build '<nixpkgs>' -A carlito -o <dir>/carlito` (con `-o`, o el GC la borra) +
un `fonts.conf` que la incluya y `FONTCONFIG_FILE=...`. `add_section`, `add_org_line` y
`add_role_line` llevan `keep_with_next` para no dejar titulos huerfanos.

Contenido: incidencias de Lucky = solo las de ERP en `apuntes` (rama `lucky`,
`profile/incidencias.md`), no las "tooling". **Nunca** en CV ni material publico: "CEH"
(no lo tiene: es un curso gratuito de 8 horas), la auditoria de seguridad del ERP
(expone al empleador), "matching semantico" (el matcher es keyword literal), ni
"auto-postulacion".
