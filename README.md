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
  tests/fixtures.json       correos reales de ejemplo (uno por formato)
refresh/
  PROMPT.md                 prompt de la tarea programada semanal
  reports/AAAA-MM-DD.md     resumen de cada refresco
```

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
Campos adicionales sugeridos al enriquecer: `w` (web oficial), `fin` (rondas cerradas, lista de `{importe, fecha, fuente}`),
`mk` (producto en mercado: true/false/""), `fuentes` (lista de URLs). `validate.py` avisa de campos desconocidos pero no falla.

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
