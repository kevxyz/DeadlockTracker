# Deadlock Ledger

Aplicación de escritorio para Windows para ver tus partidas y estadísticas de Deadlock:
héroes, tendencias, amigos y los últimos parches. La interfaz es Qt Quick (QML) con tema
noir art déco y la lógica está en Python. Incluye además el dashboard web en Streamlit que
había al principio (`dashboard.py`).

Es un proyecto de fans. No tengo relación con Valve. Deadlock y sus personajes son de Valve.
Las imágenes, iconos, fuentes y sonidos oficiales salen de la API de assets de
deadlock-api.com (`assets/api` y `assets/sounds`); el arte extra de la wiki comunitaria
(deadlock.wiki) sigue en `assets/heroes`. Las fuentes son Radiance, Marcellus SC y Barlow
(SIL Open Font License, ver `assets/fonts/OFL-*.txt`).

## Cómo funciona

- Necesitas Python 3.14.
- Al abrir la app por primera vez te pide tu cuenta de Steam (nombre, URL del perfil,
  SteamID64 o ID). La eliges tú, no se muestra la de nadie más.
- Las partidas se descargan de la API de deadlock-api y se guardan en una base SQLite local
  en `%LOCALAPPDATA%\DeadlockTracker\deadlock.db`. También puedes apuntar a otra base con
  la variable `DEADLOCK_DB`.
- La sincronización se hace en segundo plano, así que la ventana nunca se queda colgada.
- El idioma por defecto es inglés. En Ajustes puedes cambiar a español y se aplica al momento.
- Los assets se pueden volver a descargar con `python scripts/sync_assets.py` (deja un
  reporte en `assets/api/report.json`).

## Pantallas

1. **Resumen**: tu héroe principal, winrate, racha, rango y tus últimas partidas.
2. **Historial**: todas las partidas con filtros, búsqueda y orden. Al hacer clic en una ves
   el detalle: equipos, objetos con sus iconos, daño y comparación entre jugadores.
3. **Héroes**: tus héroes con winrate, KDA y una ficha por héroe. El botón **Galería** abre
   los 61 héroes y los 179 objetos oficiales con su arte de la API y búsqueda.
4. **Tendencias**: winrate y KDA a lo largo del tiempo, mapa de calor por día y hora,
   progreso de rango y objetos más ganadores con su icono.
5. **Amigos**: estadísticas de los jugadores con los que más juegas.
6. **Parches**: los últimos 5 parches oficiales, con los héroes mejorados en verde y los
   nerfeados en rojo. Al pulsar un héroe ves qué cambió, línea por línea.
7. **Ajustes**: tema, cuenta, sonido, idioma, sincronización, ventana y copias de seguridad.

Hay 17 temas con la estética de distintos héroes o patrones (Hidden King y Archmother entre
ellos) para elegir en Ajustes. Los cambios de tema, pantalla y hover tienen animaciones
suaves; el arte de héroe y los efectos de fondo se pausan en segundo plano. En Ajustes están
las opciones **Reducir movimiento**, **Modo rendimiento** y **Vista compacta**.

Sonidos oficiales de la interfaz (hover, clic, cambio de pantalla, tema, carga, victoria,
derrota y selección de héroe) con volumen bajo por defecto y silencio guardado. El sonido
totalmente se calla cuando la ventana no está activa o está minimizada (por ejemplo,
durante una partida).

Atajos: `Ctrl+1` a `Ctrl+7` cambian de pantalla, `F5` sincroniza, `F3` muestra los FPS,
`F11` maximiza y `Alt+F4` cierra (o esconde la app en la bandeja si lo tienes activado).

## Overlay en vivo

En **Ajustes → Overlay en vivo** puedes activar una ventana pequeña encima del juego. Muestra tu héroe, tu equipo, el equipo enemigo y los objetos recomendados para la partida: una build por ranura (arma, vitalidad y espíritu) y objetos que rinden mejor contra ese equipo, según estadísticas públicas de los últimos 7 días de deadlock-api.com.

El overlay es de **solo lectura**:

- No lee memoria del juego, no inyecta código, no modifica archivos del juego y no envía entradas.
- **Lectura automática de la pantalla:** cada ~2 s captura solo la banda superior de la pantalla (la barra de héroes del HUD) y reconoce los retratos contra las cartas locales de héroes. Detecta tu héroe (por el recuadro azul de Sapphire o ámbar de Amber), tu equipo y los enemigos, tanto en 6v6 como en Street Brawl 4v4. No hay que calibrar nada y la imagen no sale de tu equipo. El overlay aparece solo al entrar en una partida y se oculta al salir.
- **Mostrar u ocultar:** pulsa **F8** en cualquier momento (atajo global de Windows), o usa el interruptor **Mostrar overlay en pantalla** en Ajustes y la bandeja del sistema.
- **Respaldo opcional:** el registro del juego (`-condebug` en Steam → Deadlock → Propiedades → Opciones de lanzamiento) y la lista pública de partidas activas de deadlock-api.com (retransmisión del modo espectador, con 60–90 s de retraso) completan la plantilla y el héroe si la pantalla no los ve.
- Es una ventana normal de Windows sin foco y con clics atravesados. La app excluye el overlay de su propia captura (Windows 10 2004 o posterior), así que puede estar encima del HUD sin tapar los retratos. En pantalla completa exclusiva puede no verse: usa ventana sin bordes.

Valve no publica una política específica de overlays para Deadlock. Este diseño evita todo lo que las normas de VAC sancionan (leer o modificar el proceso del juego o inyectar código). La captura de pantalla es externa, como la de una grabadora u Overwolf, y solo lee la banda superior del HUD. Aun así, no hay garantía oficial de Valve.

## Cómo ejecutarla

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install pytest pytest-qt
.\.venv\Scripts\python.exe desktop_app.py
```

Para el dashboard web: `streamlit run dashboard.py`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Comprobaciones de diseño:

```powershell
.\.venv\Scripts\python.exe scripts\audit_layout.py out_dir
.\.venv\Scripts\python.exe scripts\bench_desktop.py
```

## Crear el .exe

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm "Deadlock Tracker.spec"
& ".\dist\Deadlock Tracker\Deadlock Tracker.exe"
```

Sale una carpeta `dist\Deadlock Tracker\` con el `.exe` y sus archivos (incluye QML,
traducciones, fuentes, assets de la API y sonidos). El `.exe` no está firmado, así que
Windows puede avisar la primera vez.

## Crear el instalador

Primero genera el `.exe` con el paso anterior. Luego instala Inno Setup 6 y compila:

```powershell
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" DeadlockTracker.iss
```

El resultado queda en `dist\installer\DeadlockTracker-Setup-2.1.0.exe`. El instalador copia
la app, crea un acceso directo en el Escritorio (opcional) y en el Menú Inicio, y deja un
desinstalador. Se instala para tu usuario, sin pedir permisos de administrador. Si cambias
la versión en `services/__init__.py`, actualiza también `MyAppVersion` en el `.iss`.

## Estructura del proyecto

```
desktop_app.py          punto de entrada de la app de escritorio
deadlock_tracker.py     lógica de la API, la base y las estadísticas
data/                   base de datos, modelos, cálculo de estadísticas, parches
services/               caché, ajustes, audio, galería, assets_api, sincronización,
                        exportar, copias, parches...
viewmodels/             lógica de cada pantalla para QML (incluye galería y audio)
ui/                     ventana, QML, temas, iconos y traducciones
assets/                 fuentes, iconos, texturas, arte de héroes de la wiki,
                        assets/api (API oficial), sonidos y temas
scripts/                utilidades: sincronizar assets, auditoría de layout, benchmark,
                        icono y recursos de escritorio
test_*.py               pruebas
Deadlock Tracker.spec   configuración de PyInstaller
DeadlockTracker.iss     configuración del instalador de Inno Setup
```

## Notas

- La comprobación de actualizaciones solo avisa y abre el enlace de GitHub Releases; no
  descarga ni instala nada.
- Para editar textos: `pyside6-lupdate ui/qml -ts ui/translations/deadlock_en.ts`, traducir
  con Qt Linguist y luego `pyside6-lrelease ui/translations/deadlock_en.ts -qm
  ui/translations/deadlock_en.qm`.
