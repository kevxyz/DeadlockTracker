# Deadlock Tracker

Aplicación de escritorio para Windows para ver tus partidas y estadísticas de Deadlock:
héroes, tendencias, amigos y los últimos parches. La interfaz es Qt Quick (QML) y la lógica
está en Python. Incluye además el dashboard web en Streamlit que había al principio
(`dashboard.py`).

Es un proyecto de fans. No tengo relación con Valve. Deadlock y sus personajes son de Valve.
Los renders e iconos de héroes vienen de la wiki comunitaria (deadlock.wiki) y las fuentes
son Marcellus SC y Barlow (licencia SIL Open Font, ver `assets/fonts/OFL-*.txt`).

## Cómo funciona

- Necesitas Python 3.14.
- Al abrir la app por primera vez te pide tu cuenta de Steam (nombre, URL del perfil,
  SteamID64 o ID). La eliges tú, no se muestra la de nadie más.
- Las partidas se descargan de la API de deadlock-api y se guardan en una base SQLite local
  en `%LOCALAPPDATA%\DeadlockTracker\deadlock.db`. También puedes apuntar a otra base con
  la variable `DEADLOCK_DB`.
- La sincronización se hace en segundo plano, así que la ventana nunca se queda colgada.
- El idioma por defecto es inglés. En Ajustes puedes cambiar a español y se aplica al momento.

## Pantallas

1. **Resumen**: tu héroe principal, winrate, racha, rango y tus últimas partidas.
2. **Historial**: todas las partidas con filtros, búsqueda y orden. Al hacer clic en una ves
   el detalle: equipos, objetos, daño y comparación entre jugadores.
3. **Héroes**: tus héroes con winrate, KDA y una ficha por héroe.
4. **Tendencias**: winrate y KDA a lo largo del tiempo, mapa de calor por día y hora y
   progreso de rango.
5. **Amigos**: estadísticas de los jugadores con los que más juegas.
6. **Parches**: los últimos 5 parches oficiales, con los héroes mejorados en verde y los
   nerfeados en rojo. Al pulsar un héroe ves qué cambió, línea por línea.
7. **Ajustes**: tema, cuenta, idioma, sincronización, ventana y copias de seguridad.

Hay 15 temas con la estética de distintos héroes para elegir en Ajustes.

Atajos: `Ctrl+1` a `Ctrl+7` cambian de pantalla, `F5` sincroniza, `F3` muestra los FPS,
`F11` maximiza y `Alt+F4` cierra (o esconde la app en la bandeja si lo tienes activado).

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

## Crear el .exe

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm "Deadlock Tracker.spec"
& ".\dist\Deadlock Tracker\Deadlock Tracker.exe"
```

Sale una carpeta `dist\Deadlock Tracker\` con el `.exe` y sus archivos. El `.exe` no está
firmado, así que Windows puede avisar la primera vez.

## Estructura del proyecto

```
desktop_app.py          punto de entrada de la app de escritorio
deadlock_tracker.py     lógica de la API, la base y las estadísticas
data/                   base de datos, modelos, cálculo de estadísticas, parches
services/               caché, ajustes, sincronización, exportar, copias, parches...
viewmodels/             lógica de cada pantalla para QML
ui/                     ventana, QML, temas, iconos y traducciones
assets/                 fuentes, iconos, texturas y arte de héroes
scripts/                utilidades: descargar arte, auditoría de layout, benchmark
test_*.py               pruebas
Deadlock Tracker.spec   configuración de PyInstaller
```

## Notas

- La comprobación de actualizaciones solo avisa y abre el enlace de GitHub Releases; no
  descarga ni instala nada.
- Para editar textos: `pyside6-lupdate ui/qml -ts ui/translations/deadlock_en.ts`, traducir
  con Qt Linguist y luego `pyside6-lrelease ui/translations/deadlock_en.ts -qm
  ui/translations/deadlock_en.qm`.
