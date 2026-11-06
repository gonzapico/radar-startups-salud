# Radar de startups de salud

Web privada de Gon con startups de salud digital, biotech y medtech extraídas de su Gmail
(BioExpert Network, Capital Cell y StartUp Health). Se refresca sola cada viernes.

- **Web (privada, solo Gon):** https://claude.ai/artifact/LxonRPLvJ9aPSsoPrmxm7T
- **Datos:** `startups-data.json` (misma ruta siempre; la web lo lee como archivo estático)
- **Repositorio de destino:** `PENDIENTE` — Gon indica `owner/repo` y ruta; hasta entonces la web y el JSON viven en el artifact de arriba.
  Formato esperado de esta línea cuando se configure: `Repositorio de destino: gonzapico/<repo> (ruta: startups-data.json, rama: main)`.

## Estructura

```
index.html                  web (tarjetas, buscador, Digital/Todas, país, fuente, orden)
startups-data.json          datos (ver "Estructura del JSON")
pipeline/
  common.py                 fechas, normalización de nombres, heurística digital
  parse_bioexpert.py        correos de heidi@capitalcell.net (3 formatos)
  parse_capitalcell.py      avisos "Nueva oportunidad de inversión en X" (*@capitalcell.net)
  parse_startuphealth.py    boletines de info@startuphealth.com (heurística "X is/has/...")
  noise.txt                 nombres que NO son startups (personas, temas, países, secciones)
  merge.py                  fusiona candidatos sin duplicar, actualiza contadores, escribe resumen
  validate.py               JSON válido, campos, sin duplicados (código 1 si falla)
  make_standalone.py        genera radar.html con el JSON incrustado para abrir en local
  fetch.py                  abre una web vía el proxy y la devuelve como texto (+ enlaces LinkedIn)
  enrich_merge.py           fusiona resultados de enriquecimiento exigiendo fuente en cada dato
  tests/fixtures.json       correos reales de ejemplo (uno por formato)
refresh/
  PROMPT.md                 prompt de la tarea programada semanal
  reports/AAAA-MM-DD.md     resumen de cada refresco
  enrich/BRIEF.md           instrucciones para los subagentes de enriquecimiento (Tarea 2)
  enrich/batches/           lotes de entrada · enrich/out/ resultados · enrich/REPORT-*.md informes
```

La web (`index.html`) carga jsvectormap 1.6.0 desde jsDelivr para el atlas; el resto es HTML/CSS/JS propio.
Módulos: pulso mensual (fichas por mes, 36 meses; excluye la fuente Referencia), indicadores (startups, países,
especialidades, ronda buscada y capital cerrado sumados por moneda, en mercado), atlas por país (clic = filtro;
"Europa"/"Mundo"), nube de especialidades (tamaño = nº de startups; al seleccionar una, las demás se reagrupan por
coincidencia; azul = tecnología/plataforma, tinta = área clínica), pipeline de fase (de idea a ventas, más la
madurez de las scale-ups de referencia; clic = filtro), filtros de fase, mercado y fuente, vista fichas/tabla
ordenable, chips de filtros activos y fichas con los datos ampliados enlazando la fuente de cada dato. Los nombres
de especialidad y de fase se unifican solo en pantalla (p. ej. Gynecology → Gynaecology; "Sales, Licensing Phases"
→ "Sales, Licensing"). Inspiración: la web previa de Gon con Perplexity
(https://ia.gonzapico.com/salud_digital/startups_europe/): tiles de KPIs, filtros de fase/madurez y tabla.

Fuente **Referencia**: las 49 scale-ups europeas de esa web previa, importadas con `pipeline/import_referencia.py`
(`refresh/enrich/referencia-perplexity-2026-04.json`) con `src: "Referencia"`, `d: "Apr 2026"` y nota "pendientes
de contrastar" hasta que el enriquecimiento las verifica con fuentes. No entran en el pulso ni en el refresco semanal.

## Tarea 1 · Refresco semanal (viernes 09:00 Atlantic/Canary)

Tarea programada en Claude Code: `🩺 Radar de startups — refresco semanal` (id `trig_01DKbam4XaJEgtfbxGW36DMd`,
cron `CRON_TZ=Atlantic/Canary 0 9 * * 5`). Dispara dentro de la sesión que montó el proyecto
(`session_01Hm2X3RKekVcHHPSewLP5Bv`), que tiene Gmail conectado; la organización no permite adjuntar conectores a
tareas que abren sesión nueva desde la API. Si se prefiere una sesión limpia cada semana, crear la tarea desde la
interfaz de tareas programadas de claude.ai con Gmail activado y el texto de `refresh/PROMPT.md` como prompt
(y desactivar la actual). Pasos de cada ejecución:

1. Gmail, últimos 7 días: `heidi@capitalcell.net`, `*@capitalcell.net`, `info@startuphealth.com`.
2. Texto plano de cada correo → `refresh/work/messages.json` → parsers → candidatos.
3. Revisión de ruido (StartUp Health), `merge.py` (dedup por nombre normalizado y por enlace BioExpert), `validate.py`.
4. Si valida: se publica `startups-data.json` en el artifact (y en el repo cuando esté configurado) y se guarda el resumen en `refresh/reports/`.
   Si no valida o falla Gmail/publicación: se conserva el JSON anterior y se avisa a Gon por correo.
5. Resumen por correo a Gon: startups añadidas, fichas completadas, huecos, errores.

Ejecutar a mano (con `messages.json` ya volcado):

```bash
cd pipeline
python3 parse_bioexpert.py ../refresh/work/messages.json -o ../refresh/work/bioexpert.json
python3 parse_capitalcell.py ../refresh/work/messages.json -o ../refresh/work/capitalcell.json
python3 parse_startuphealth.py ../refresh/work/messages.json -o ../refresh/work/startuphealth.json
python3 merge.py --data ../startups-data.json --candidates ../refresh/work/bioexpert.json ../refresh/work/startuphealth.json --campaigns ../refresh/work/capitalcell.json --sources "Gmail 7d"
python3 validate.py ../startups-data.json
```

Formato de `messages.json`: lista de `{"id", "from", "subject", "date" (ISO), "body" (texto plano)}`.

## Tarea 2 · Enriquecimiento (bajo demanda)

Para cada startup, completar `y` (año de fundación), `fo` (fundadores, con enlace a LinkedIn solo si
la propia web de la startup lo publica), financiación cerrada hasta la fecha (importe y fecha), web oficial
y si tiene producto sanitario en mercado. Fuentes: web oficial, registros públicos (Crunchbase público, prensa).
Cada dato con su fuente; sin dato = campo en blanco; las discrepancias entre fuentes se reportan, no se resuelven.

Cómo se hace (primera pasada: 2026-11-05/06):

1. `refresh/enrich/batches/batch-NN.json`: lotes de 23 startups (fichas BioExpert completas primero).
2. Un subagente por lote sigue `refresh/enrich/BRIEF.md` y escribe `refresh/enrich/out/batch-NN.json`.
   Herramientas: WebSearch para localizar y `pipeline/fetch.py URL [--links linkedin]` para abrir webs
   (WebFetch está bloqueado en el entorno; las fichas de BioExpert exigen login y no se leen).
3. `pipeline/enrich_merge.py --data startups-data.json --inputs "refresh/enrich/out/*.json"` fusiona exigiendo
   fuente en cada dato (lo que no la tenga se descarta y se lista), nunca sobrescribe un valor distinto (lo anota
   como discrepancia) y escribe `refresh/enrich/REPORT-AAAA-MM-DD.md`. Solo guarda si `validate.py` pasa.

Campos que añade (todos opcionales): `w` web oficial · `y_src` fuente del año · `fos` fundadores
`[{n, role, src, li, li_src}]` (`li` solo si `li_src` es una página de la web oficial) · `fin` rondas cerradas
`[{r, a, d, src}]` · `mk` producto sanitario en mercado (true/false) con `mk_src` y `mk_note` · `enr` fecha de
revisión · `enr_src` URLs consultadas · `enr_notes` discrepancias y dudas. `validate.py` exige fuente en cada uno.

## Estructura del JSON

Cabecera: `generado`, `fuentes`, `total_startups`, `bioexpert`, `startup_health`, `bioexpert_con_ficha_completa`, `nota`.

`startups[]`: `n` nombre · `c` país · `s` sectores (lista) · `st` fase · `f` ronda que busca · `t` idea/pitch ·
`d` fecha del correo (`5 Nov 2026`) · `dg` digital/IA (heurística sobre sector y pitch) · `y` año fundación ·
`fo` fundadores · `u` enlace fuente · `src` `BioExpert` | `StartUp Health`.

`campanias_capital_cell[]`: `n` · `d` · `f` (objetivo / mínimo) · `t` · `dg` · `u` (enlace a la campaña).

La lista va de más reciente a más antigua. Lo que no consta en el correo queda en blanco. Nada se inventa.

## Reglas

- Web privada: nada se publica públicamente sin el OK explícito de Gon.
- Datos siempre con fuente; sin dato = campo en blanco.
- Cada refresco informa de qué se añadió y qué huecos quedan.
- Deduplicación: nombre normalizado (minúsculas, sin acentos/símbolos/sufijos legales). Si el nombre ya existe,
  solo se rellenan campos vacíos. En BioExpert, si el enlace `/projects/slug/` ya existe (avance "Check out X"),
  se completa esa ficha en vez de crear otra.

## Historial

- 2026-11-05 · Puesta en marcha. JSON de partida con 553 fichas; fusionados 2 duplicados reales
  (Paindrainer / Paindrainer AB, IRM-Life / IRM.Life) → 551. Ver `refresh/reports/2026-11-05.md`.
  Web publicada en privado; tarea semanal creada (primera ejecución: viernes 6 nov 2026, 09:00 Canarias).
- 2026-11-06 · Web v2 (pulso, atlas, nube de especialidades) y v3 (indicadores, pipeline de fase, tabla, filtros
  de fase y mercado). Fuente Referencia (+49) → 600. Tarea 2: enriquecimiento por lotes con fuentes
  (`refresh/enrich/REPORT-2026-11-06.md`). Refresco semanal ejecutado a mano (la tarea programada coincidió con un
  reinicio del contenedor): +1 (CleoCare) → 601. Red del entorno abierta (sin restricciones) para abrir webs.
