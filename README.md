# Deadlock Ledger

**Tu historial de Deadlock, ordenado, bonito y siempre a mano.**

¿Querés saber si tu winrate está subiendo? ¿Qué héroe te conviene jugar hoy? ¿Qué objetos rinden contra ese equipo? ¿En qué parche nerfearon a tu main? Deadlock Ledger responde todo eso en una app de escritorio rápida, con una interfaz oscura estilo noir art déco que te va a encantar.

> [!NOTE]
> Proyecto hecho por fans, sin relación con Valve. Deadlock y sus personajes son de Valve.

![Versión](https://img.shields.io/badge/versión-2.1.0-c9a227)
![Plataforma](https://img.shields.io/badge/Windows-10%20y%2011-2b6cb0)
![Idioma](https://img.shields.io/badge/idioma-español%20e%20inglés-4a5568)

---

## ✨ Qué te da

- 📊 **Resumen al instante** — tu héroe principal, winrate, racha, rango y últimas partidas.
- 🕘 **Historial completo** — filtrá, buscá y abrí cada partida: equipos, objetos, daño y comparación entre jugadores.
- 🦸 **Tus héroes** — winrate y KDA por héroe, más una galería con los 61 héroes y 179 objetos oficiales.
- 📈 **Tendencias** — cómo evolucionan tu winrate y tu KDA, mapas de calor por día y hora, y rango a lo largo del tiempo.
- 🤝 **Amigos** — estadísticas de los jugadores con los que más compartís partida.
- 📰 **Parches** — los últimos cambios oficiales, con héroes mejorados en verde y nerfeados en rojo. Hacé clic en uno y mirá el detalle línea por línea.
- 🎨 **17 temas** inspirados en héroes y patrones (Hidden King y Archmother entre ellos), con sonidos oficiales suaves y animaciones que podés pausar.
- 🎯 **Overlay en vivo** — tu héroe, tu equipo, el equipo rival y builds recomendadas, encima del juego. Solo lectura y sin que tengas que configurar nada.
- 🌐 **En tu idioma** — inglés por defecto y español en Ajustes, con cambio al instante.

---

## 🚀 Cómo empezar

1. Descargá el instalador más reciente desde **[GitHub Releases](https://github.com/kevxyz/DeadlockTracker/releases)**.
2. Ejecutalo. Se instala para tu usuario, sin pedir permisos de administrador.
3. Abrí **Deadlock Ledger** y elegí tu cuenta de Steam (nombre, URL del perfil o SteamID).
4. Listo. Las partidas se descargan solas en segundo plano.

> [!TIP]
> El `.exe` no está firmado, así que Windows puede mostrar un aviso la primera vez. Es normal. Elegí "Más información → Ejecutar de todas formas".

También hay una versión web en Streamlit (`dashboard.py`) si preferís verlo en el navegador.

---

## 🎯 Overlay mientras jugás

En **Ajustes → Overlay en vivo** activás una ventanita que se coloca sobre el juego. Muestra:

- Tu héroe y tu equipo.
- El equipo enemigo.
- Una build recomendada por tipo (arma, vitalidad y espíritu) y objetos que rinden mejor contra ese equipo, según datos públicos de los últimos 7 días.

**Lo que tenés que saber:**

- **Se aparece solo** cuando entrás a una partida y desaparece cuando salís.
- **Se muestra u oculta** con **F8** en cualquier momento, o desde la bandeja del sistema.
- **Reconoce los retratos** de la barra superior del HUD (6v6 y Street Brawl 4v4) y distingue a los héroes muertos. No hace falta calibrar nada.
- **Es una ventana normal** sin foco: podés hacer clic a través de ella. En pantalla completa exclusiva puede no verse; usá modo ventana sin bordes.
- **Es de solo lectura:** no lee la memoria del juego, no modifica sus archivos, no inyecta código y no envía entradas. La imagen no sale de tu equipo. Aun así, Valve no publica una política oficial de overlays para Deadlock, así que no hay garantía de su parte.

---

## ⚡ Atajos de teclado

| Tecla | Acción |
| --- | --- |
| `Ctrl+1` … `Ctrl+7` | Cambiar de pantalla |
| `F5` | Sincronizar partidas |
| `F3` | Mostrar los FPS |
| `F8` | Mostrar u ocultar el overlay |
| `F11` | Maximizar la ventana |
| `Alt+F4` | Cerrar (o esconder en la bandeja) |

---

## 🧩 Si te gusta el detalle técnico

<details>
<summary>Para curiosos: cómo está hecho</summary>

- Escritorio en **Python 3.14** con interfaz **Qt Quick (QML)**. Lógica de API, base **SQLite** local y estadísticas en `deadlock_tracker.py` y `data/`.
- Los datos vienen de la API pública de **deadlock-api.com**. Tus partidas se guardan en `%LOCALAPPDATA%\DeadlockTracker\deadlock.db` (o en la base que indiques con `DEADLOCK_DB`).
- El overlay es una **ventana Qt sin foco y con clics atravesados**. Captura solo la banda superior de la pantalla y compara retratos con las cartas locales de héroes. Si la pantalla no alcanza, puede apoyarse en el registro del juego (`-condebug`) y en la lista pública de partidas activas.
- Arte, iconos, fuentes y sonidos oficiales salen de la API de assets de deadlock-api.com. El arte extra de la wiki comunitaria (deadlock.wiki) sigue en `assets/heroes`. Las fuentes Radiance, Marcellus SC y Barlow usan la licencia SIL Open Font License (ver `assets/fonts/OFL-*.txt`).
- Para desarrolladores: los tests corren con `.\.venv\Scripts\python.exe -m pytest -q`, la auditoría de diseño con `scripts\audit_layout.py` y el `.exe` se arma con PyInstaller (`Deadlock Tracker.spec`). El instalador se compila con Inno Setup 6 (`DeadlockTracker.iss`).

</details>

---

## 💬 Créditos y avisos

- Hecho por fans, sin relación con Valve. Deadlock y sus personajes pertenecen a Valve.
- Datos y assets de la comunidad de **deadlock-api.com** y **deadlock.wiki**.
- La comprobación de actualizaciones solo avisa y abre la página de Releases; nunca descarga ni instala nada por su cuenta.

¡Que lo disfrutes y que suban tus partidas! 🏆
