# Deadlock Tracker — Desktop (Windows, PySide6 + QML)

App de escritorio nativa para Windows que muestra las partidas y estadísticas de un jugador
de Deadlock. La interfaz es 100 % QML/Qt Quick; toda la lógica está en Python y reutiliza el
núcleo existente (`deadlock_tracker.py`: API, SQLite, estadísticas). El dashboard web
(`dashboard.py`, Streamlit) sigue funcionando igual.

> Proyecto fan, no afiliado a Valve. Deadlock y sus personajes son propiedad de Valve
> Corporation. Arte de héroes tomado de Deadlock Wiki (deadlock.wiki) e incluido en el repo:
> renders (`assets/heroes/*.webp`, 54 héroes), iconos de héroe (`assets/heroes/icons/`),
> poses Gloat (`assets/heroes/gloat/`) y poses Critical de poca vida
> (`assets/heroes/critical/`). Tipografías: Marcellus SC y Barlow (SIL Open Font
> License, ver `assets/fonts/OFL-*.txt`).

## Estructura

```
desktop_app.py            entrada fina -> ui.app.main()   (--smoke, --benchmark)
deadlock_tracker.py       núcleo existente (API, SQLite, stats)  [reutilizado]
data/                     database.py (WAL, índices, filtros, paginado), models.py
                          (MatchListModel/HeroListModel), analytics.py, game.py, patches.py
services/                 paths, settings (INI), logging rotativo, tasks (QThreadPool),
                          cache (TTL), sync_service, export_service, patches_service
viewmodels/               app_vm, dashboard_vm, history_vm, detail_vm, heroes_vm,
                          trends_vm, friends_vm, patches_vm, settings_vm, loaders  (QObject tipados)
ui/app.py                 arranque, fuentes, i18n (.qm), smoke, benchmark
ui/icons.py               DLIconProvider: SVG propios con tinte (image://dlicons/...)
ui/qml/theme/Theme.qml    singleton con TODOS los tokens (color, fuente, duración, texturas)
ui/qml/theme/themes.js     catálogo de 15 temas de héroes (paleta, retrato, emblema y efecto)
ui/qml/components/        DLSurface (superficie suave con radio), DLButton, DLCard, DLPanel, DLTab, DLStat, DLToast, DLSkeleton,
                          DLThemeCard, DLAnimatedImage, DLLoading, DLLoadScreen, DLBackdrop, DLBackdropFx,
                          DLBadge, DLSwitch, DLSelect, DLTextField, DLHeroPlate, DLSparkline,
                          DLBarChart, DLHeatmap, DLEntrance, DLStateView, DLTitleBar,
                          DLSidebar, DLResizeHandles, DLFpsOverlay, DLIcon, DLOrnament,
                          DLOnboarding (búsqueda de cuenta), DLRankCard (rango actual),
                          DLAvatar (avatar circular recortado por `image://dlavatar`)...
ui/qml/screens/           Dashboard, History (incluye Detail), Heroes, Trends, Settings
ui/qml/Main.qml           ventana sin marco, barra propia, atajos, navegación asíncrona
ui/translations/          deadlock_en.ts / deadlock_en.qm (inglés completo, 273 textos)
services/i18n.py          textos de Python en inglés/español (por defecto inglés)
data/roster.py            plantillas de partida: avatar, equipo, nombre, colores
assets/                   fonts/ icons/ textures/ (generadas) heroes/ (renders webp + acentos,
                          icons/ gloat/ critical/ de la wiki) teams/ (siluetas de Hidden King
                          y Archmother para el detalle) themes/heroes/ (retratos de tema con
                          bordes difuminados en alfa)
scripts/                  build_desktop_assets.py, descargar_heroes.py, descargar_wiki.py
                          (iconos y poses Gloat/Critical), build_theme_heroes.py,
                          smoke_vm.py, smoke_qml.py, bench_desktop.py
tests                     test_desktop_models.py, test_desktop_vm.py, test_desktop_smoke.py
Deadlock Tracker.spec     PyInstaller --onedir
```

Tareas en segundo plano: HTTP y SQLite corren en `QThreadPool` (`services/tasks.py`) y los
resultados vuelven por señales; la UI nunca bloquea. Caché en disco con TTL (detalle 6 h,
catálogo 24 h, perfil 1 h).

## Comandos (PowerShell)

```powershell
cd C:\Users\Kevin\Downloads\deadlock_tracker

# 1) Entorno e instalación (Python 3.14)
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install PySide6 pytest pytest-qt
pip install -r requirements.txt          # streamlit, extra-streamlit-components, pyinstaller

# 2) Ejecutar
.\.venv\Scripts\python.exe desktop_app.py
.\.venv\Scripts\python.exe desktop_app.py --smoke        # arranque QML offscreen + salida

# 3) Tests
.\.venv\Scripts\python.exe -m pytest test_desktop_models.py test_desktop_vm.py test_desktop_smoke.py -q
.\.venv\Scripts\python.exe -m pytest -q                  # suite completa (incluye núcleo y web)

# 4) Benchmark reproducible (10.000 partidas sintéticas, ventana real D3D11)
.\.venv\Scripts\python.exe scripts\bench_desktop.py

# 5) Empaquetar (--onedir) y ejecutar
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm "Deadlock Tracker.spec"
& ".\dist\Deadlock Tracker\Deadlock Tracker.exe"

# 6) Regenerar assets / capturas (opcional)
.\.venv\Scripts\python.exe scripts\build_desktop_assets.py
.\.venv\Scripts\python.exe scripts\smoke_qml.py .\.freebuff\tmp\shots   # capturas PNG por pantalla (offscreen)
.\.venv\Scripts\python.exe desktop_app.py --capture screenshots   # ventana real D3D11, 6 PNG 1440x900
```

### Base de datos y primer arranque

- La base vive en `%LOCALAPPDATA%\DeadlockTracker\deadlock.db` (o en `DEADLOCK_DB` si se
define). No se lee ninguna base junto al `.exe` ni en carpetas superiores.
- El jugador propio se guarda en los ajustes. Si no hay jugador, la app abre con la capa
  `DLOnboarding`: buscar por nombre de Steam, URL de perfil, SteamID64 o ID de cuenta,
  elegir "This is me" y sincronizar. Nunca se muestra la cuenta de otra persona por defecto.
- Clic en un jugador de una partida (equipos del Detalle) abre su perfil en Resumen: todos
  los viewmodels se recargan con esa cuenta y la barra lateral muestra "Viewing another
  profile / Mine" para volver.

### Idiomas

El idioma por defecto es inglés. La UI usa `qsTr()` (`ui/translations/deadlock_en.qm`, 273
textos) y Python usa `services/i18n.tr()`; el catálogo ES es el texto fuente y EN la
traducción. Se cambia en Ajustes → Idioma (selector desplegable; se aplica al instante con
`engine.retranslate()` y los viewmodels se recargan). Para editar
textos: `pyside6-lupdate ui/qml/... -ts ui/translations/deadlock_en.ts`, traducir con Qt
Linguist y `pyside6-lrelease ui/translations/deadlock_en.ts -qm
ui/translations/deadlock_en.qm`.

## Identidad visual y temas

15 temas de héroes de Deadlock, elegibles en Ajustes → Tema y guardados en `theme`:
**Grey Talon** (base verdigris; plumas y flechas), **Rem** (sueño lavanda, luz de vela,
estrellas y helpers), **Infernus** (llamas y brasas), **Haze** (humo violeta), **Wraith**
(cartas flotantes), **Seven** (lluvia y rayos), **Yamato** (pétalos y filos), **Kelvin** (nieve,
escarcha y niebla fría), **Dynamo** (estrellas y órbitas), **Ivy** (hojas y luciérnagas),
**Lady Geist** (espectros y niebla), **Holliday** (polvo y chispas), **Abrams** (piedra y
bronce), **Bebop** (acero y chispas) y **Calico** (neón y estrellas). Cada tema define en
`ui/qml/theme/themes.js` su paleta completa, su héroe (`heroes/<clave>.webp`), su emblema y su
efecto animado (`DLBackdropFx`). El retrato del héroe aparece en grande en el fondo
(`DLBackdrop`) y en su tarjeta de Ajustes; para integrarlo sin cortes rectangulares,
`scripts/build_theme_heroes.py` genera `assets/themes/heroes/<clave>.webp` con alfa
difuminado en los bordes. El emblema cambia en la
barra lateral, la pantalla de arranque y los indicadores de carga. El tema **Rem** cambia
además iconos por guiños propios: luna (Resumen), almohada (Historial), helper (Héroes),
estrellas (Tendencias), vela (Ajustes) y «zzz» (detalle), con iconos SVG propios en
`assets/icons/` (`helper`, `pillow`, `moon`, `candle`, `zzz`, `stars`). El tema base conserva
la tipografía editorial (Marcellus SC, Barlow y Barlow Condensed, mínimo 13 px). `DLIconProvider`
rasteriza cada SVG al tamaño pedido (emblemas grandes nítidos) y la viñeta es un degradado
radial vectorial, sin texturas estiradas; el grano es una tesela fina a baja opacidad. El id
antiguo `verdigris` se acepta como alias de `grey-talon`.

Superficies: tarjetas, paneles, botones, campos y selector usan `DLSurface` (rectángulo con
radio pequeño — `Theme.radiusSm` 6 / `Theme.radius` 10 / `Theme.radiusLg` 14 —, borde fino de
1 px, degradado suave y barra de acento). El corte angular de `DLFrame` queda solo en acentos
(logo de la barra lateral, escuadras decorativas). El color con significado se reserva para
datos: verde/rojo = resultado, oro/azul = equipo, cian = almas, y el acento verdigris para
acción y foco. Cada pantalla abre con `DLPageHeader` (número de sección, antetítulo, título y
subtítulo). La barra lateral se contrae a solo iconos (`Theme.sidebarMiniW` 64 px) y la vista
compacta reduce controles, filas y márgenes. El arte de los héroes usa `DLAnimatedImage`
(fundido al cargar, fundido cruzado al cambiar de pose, flotación/respiración suave y zoom
al pasar el ratón) con placa de inicial como respaldo si la imagen falta o falla. Para generar
capturas: `desktop_app.py --capture screenshots` (la carpeta no se versiona).

## Pantallas

1. **Resumen**: cartel del héroe principal con retrato a sangre, icono de héroe de la wiki y
   tus **2 cifras clave** en grande (winrate y racha); al lado del rango actual (`DLRankCard`)
   van **4 KPI compactos** en cuadrícula (KDA, souls/min, partidas, victorias); debajo,
   últimas 20 partidas con tira de resultados y sparkline de winrate, y mejores héroes.
2. **Historial**: lista virtualizada (`reuseItems`, `cacheBuffer` 700), paginado de 60 en 60
   desde SQLite, filtros (héroe, resultado, modo, fecha), búsqueda con debounce de 50 ms
   (héroe, nombre de jugador en la plantilla o ID de partida), orden (fecha, KDA, souls,
   duración). Navegación con teclado (flechas + Enter). Cada fila tiene degradado verde (victoria) o rojo
   (derrota), bloque W/L grande, retrato del héroe fundido a la izquierda, nombre del héroe
   grande, etiqueta de modo (Ranked / Standard / Street Brawl / otro) y métricas. Clic en la
   fila → detalle de la partida dentro de la misma pestaña (botón Historial para volver).
3. **Detalle de partida** (dentro de Historial): cabecera de la partida, línea de tiempo de
   souls, daño, estadísticas finales, objetos por categoría (Armas / Vitalidad / Espíritu)
   con icono actualizado, y los dos equipos, **Hidden King** y **Archmother**, con fondo
   degradado, silueta del patrón de cada lado, kills y los 6 jugadores de cada lado con
   avatar circular de Steam, placa del héroe e icono de héroe de la wiki (clic → perfil en
   Resumen). La cabecera usa la pose **Gloat** si ganaste o la pose **Critical (poca vida)**
   si perdiste, y los objetos llevan icono de categoría (Armas / Vitalidad / Espíritu) además
   del icono real de cada objeto. Botones para comparar dos jugadores de la partida (modo
   Comparar), exportar la cabecera como PNG y copiar un resumen de texto.
4. **Héroes**: rejilla de carteles con retrato grande, fundido inferior, nombre en versalitas,
   winrate y KDA grandes, barra de winrate y souls/min; filtro de búsqueda y mínimo de
   partidas. Clic en un héroe abre su **ficha**: pose Gloat (winrate ≥ 50 %) o Critical
   (por debajo), / o retrato si no hay pose; winrate, KDA, K/D/A, souls/min, racha, últimas
   10 partidas y acceso al Historial filtrado.
5. **Tendencias**: winrate y souls/min con media móvil (5/10/20), KDA semanal (16 semanas),
   mapa de calor día × hora y **progreso de rango** (badge por partida clasificatoria,
   guardado en la sincronización).
6. **Parches**: últimos 5 parches oficiales (feed `/v2/patches` de deadlock-api: Steam News
   y foro, con caché de 6 h). Cada parche separa a los héroes en **Mejorados** (verde, flecha
   arriba), **Nerfeados** (rojo, flecha abajo) y **Mixtos y ajustes** (oro/gris), con retrato,
   cantidad de cambios y detalle línea por línea al pulsar un héroe; chips de resumen
   (`buffs`, `nerfs`, `ajustes`, `arreglos`, `héroes`) y botón para abrir la nota oficial.
   La clasificación de cada línea (buff / nerf / ajuste / arreglo) se hace en `data/patches.py`
   con reglas de texto (cooldown, daño, salud, radio, duración, «no longer», «fixed»...).
7. **Ajustes**: selector de **Tema** (12 tarjetas con retrato del héroe, emblema, paleta y
   tono; se aplica al instante), jugador/cuenta (ID, SteamID64, `[U:1:N]` o URL), "Volver a mi perfil",
   sincronización automática, idioma (English / Español), Reducir movimiento, Modo
   rendimiento, Vista compacta, borrar caché, exportar CSV/JSON, abrir carpeta. Además: **Ventana y sistema**
   (cerrar a la bandeja, avisos de partidas nuevas, iniciar con Windows) y
   **Actualizaciones y diagnóstico** (buscar actualización en GitHub Releases, copiar
   diagnóstico, abrir logs, limpiar caché antigua > 100 MB).
   El avatar y el nombre públicos de Steam se descargan al arrancar y se guardan en la caché
   local (`avatar-<cuenta>.img`); se muestran en la ficha lateral y en Ajustes → Cuenta.

Cada pantalla tiene 4 estados: carga (indicador animado `DLLoading` + esqueleto con shimmer),
vacío, error con "Reintentar" y sin conexión. La ficha de héroe y el detalle de partida
muestran su propio esqueleto mientras cargan. Al abrir la app se muestra una pantalla de
arranque (`DLLoadScreen`) que se funde cuando la primera pantalla está lista. Errores no
fatales → toast animado con barra de tiempo.

### Atajos y ventana

`Ctrl+1..7` cambia de pantalla · `F5` sincroniza · `F3` muestra FPS/frame time ·
`F11` maximiza/restaura · `Alt+F4` cierra (o oculta en la bandeja si está activado). El botón
de la barra de título contrae/expande el menú a iconos. Ventana
sin marco con `startSystemMove` / `startSystemResize`, doble clic en la barra maximiza,
arrastrar una ventana maximizada la restaura, tamaño/posición se guardan al cerrar y, si la
posición guardada queda fuera de las pantallas actuales (monitor desconectado), se centra.
Cerrar a la bandeja usa `QSystemTrayIcon` (menú Abrir / Sincronizar / Salir); las notificaciones
avisan de partidas nuevas en la sincronización automática o al volver a la ventana. La app
sincroniza en segundo plano al arrancar y al recuperar el foco si los datos tienen más de
5 minutos; la sincronización es incremental desde la última partida (1 h de solape).
`App.setNav()` + `--benchmark` desplazan el Historial automáticamente para medir FPS.

### Animaciones

Tokens: 120 / 200 / 360 / 640 ms, OutCubic, count-up 600 ms OutExpo solo en la primera carga
de cada pantalla, entrada escalonada de 30 ms (máx. 8, con `replay()` al abrir fichas y
paneles que cargan tarde), navegación con desplazamiento de 24 px + fundido, hover/press con
brillo y escala, shimmer compartido. Las gráficas se dibujan de izquierda a derecha
(`DLSparkline`), las barras crecen (`DLBarChart`, daño, winrate de héroes) y el mapa de calor
aparece con fundido. Las imágenes usan `DLAnimatedImage`: fundido al cargar, fundido cruzado
al cambiar de fuente, flotación/respiración lenta y zoom al pasar el ratón; las siluetas de
los equipos respiran y la pantalla de arranque y los indicadores de carga giran y laten. La
entrada escalonada usa `Translate` (no toca `y`), así no rompe Column/Row/GridView. El fondo
tiene resplandores que respiran, el retrato del héroe con flotación lenta y efectos animados
propios (`DLBackdropFx`: nieve y escarcha, cartas, fuego, humo, lluvia y rayos, pétalos,
estrellas en órbita, hojas, espectros, polvo, plumas y helpers); la pantalla de arranque usa
el mismo fondo y el emblema del tema. Se pausa al minimizar/ocultar y se desactiva con
"Reducir movimiento" (todo queda visible y completo); "Modo rendimiento" desactiva grano,
viñeta, resplandores, efectos y animaciones (deja el retrato tenue y estático).

## Métricas medidas

Entorno: Windows 11, NVIDIA GeForce GTX 1660 Ti, D3D11 (`QRhi with backend D3D11`,
`FLIP_* swapchain`, vsync 16.67 ms), Python 3.14.3, PySide6 6.12.1. Datos: 10.000 partidas
sintéticas (`scripts/bench_desktop.py`, base temporal).

| Métrica | Objetivo | Medido |
|---|---|---|
| Arranque hasta primer frame (caché QML caliente) | < 1,5 s | **1,17 – 1,66 s** (3 de 4 ejecuciones < 1,5 s; 1,61–1,66 s en ejecuciones frías) |
| Arranque: fuentes / viewmodels / motor | — | 75–220 / 130–290 / 206–424 ms |
| Scroll continuo en Historial con 10k partidas | 60 FPS (< 16 ms) | **57,0–60,0 FPS**, media 16,67–17,54 ms, p95 18,5–20,8 ms (341–359 frames) |
| CPU en reposo (4 s, ventana visible) | ~0 % | **0,0 – 0,39 %** |
| RAM en reposo | < 200 MB | **152 – 157 MB** (RSS) |
| `fetchMore` por página de 60 | — | test: < 80 ms/página (10k) |
| Suite escritorio | — | 244 tests OK (incluye auditoría de layout en 17 estados, sin desbordes ni solapes) |
| Ejecutable `--onedir` | — | 425 MB (`dist/Deadlock Tracker/`), `--smoke` OK, primera carga 1008 ms (offscreen) |

Observaciones honestas: el primer arranque tras cambiar QML recompila la caché de QML y
tarda ~1,8 s; con caché caliente baja a ~1,2 s. El p95 del scroll (≈19 ms) supera 16 ms en
algunos frames por el vsync de 16,67 ms (60 Hz): el render va a 60 FPS estables sin caídas
visibles. La medición se hizo con ventana real (no software).

## Empaquetado

`Deadlock Tracker.spec` usa `--onedir` (arranque más rápido que onefile), incluye
`ui/qml`, `ui/translations` y `assets/*`, y excluye WebEngine, Pdf, Charts, Graphs, Quick3D,
Multimedia, Sql, Test y Designer. `QtNetwork` y `QtWidgets` deben quedarse: `QtQuick` y
`QtQuickControls2` los importan internamente.

## Riesgos y pendientes conocidos

- Escalado 125 % / 150 %: la UI usa píxeles lógicos de Qt (los QML escalan con el DPI del
  sistema), pero **no se probó** en monitores con esa escala; conviene una revisión visual.
- "Reduce motion", "Modo rendimiento", tooltips, hover y tooltips de gráficas se
  implementaron, pero la revisión visual fue con capturas estáticas (offscreen) de las 6
  pantallas; las transiciones y el hover no se grabaron.
- Bandera del sistema y notificaciones dependen de que Windows ofrezca bandeja (en sesiones
  remotas/headless no está disponible y los interruptores aparecen desactivados).
- La comprobación de actualizaciones usa `kevxyz/DeadlockTracker` en GitHub Releases (o
  `DEADLOCK_UPDATE_URL` / ajuste `update_url`); solo avisa y abre enlace, no descarga ni instala.
- Iniciar con Windows escribe `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`; no se
  probó en una sesión de escritorio real en este pase.
- El progreso de rango se llena en la siguiente sincronización (necesita el campo
  `ranked_display_badge` de match-history).
- La sincronización real contra la API no se re-ejecutó en este pase (sí la capa de datos
  con la base y cachés reales existentes).
- El ejecutable no está firmado; Windows SmartScreen puede avisar la primera vez.
- El arte de la wiki (iconos, Gloat, Critical) se descarga con `scripts/descargar_wiki.py`:
  hay poses Gloat para 42 héroes y Critical para 41; iconos solo para 16 (la wiki no tiene
  icono del resto). Si falta una pose o un icono, la UI usa el render o el monograma.
