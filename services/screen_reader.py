"""Lectura automatica de la barra superior del HUD de Deadlock (solo Qt).

No lee memoria, no inyecta codigo y no envia entradas. Captura solo la banda
superior de la pantalla (donde el HUD muestra los retratos) y compara cada
retrato con las cartas de heroes del catalogo local, en miniatura de 20x27.
Cada heroe se compara con su arte normal (card), de burla (gloat) y critico
(critical); se queda el error mas bajo por heroe.

El layout de la barra es fijo en coordenadas de 1920x1080:
- Aliados: 6 slots desde x=339, paso 88, tamano 70x95.
- Enemigos: 6 slots desde x=1071, mismo paso y tamano.
Street Brawl 4v4 ocupa los 4 slots interiores de cada lado; los slots vacios se
descartan por falta de contraste. El retrato propio lleva un marco cuadrado del
color de su equipo (azul Sapphire o ambar Amber) visible en las esquinas
superiores del slot; tambien se aceptan las tiras laterales clasicas.

Los retratos de heroes muertos salen en gris con un numero rojo de reaparicion.
Si el color no coincide y el retrato es gris, se compara en escala de grises
(correlacion normalizada) ignorando los pixeles rojos.
"""
from __future__ import annotations

import ctypes
import hashlib
import logging
import math
import sys
from pathlib import Path
from typing import Any

log = logging.getLogger("deadlock.screen")

REF_W, REF_H = 1920, 1080
SLOT_W, SLOT_H = 70, 95
ALLY_X0, ENEMY_X0 = 339, 1071
SLOT_STEP, SLOT_COUNT = 88, 6
BAND_H = 118  # alto de la banda superior a 1080 (cabe el retrato y su recuadro)
T_W, T_H = 20, 27  # miniatura que se compara
MASK_X0, MASK_X1 = 4, 16
MASK_Y0, MASK_Y1 = 2, 16
SHIFTS = (-2, 0, 2)  # desplazamientos horizontales en px de 1920
VARIANT_KEYS = ("card", "gloat", "critical")  # artes que puede mostrar el HUD
ALPHA_MIN = 215
TRIM_KEEP = 0.70  # se ignora el 30% de pixeles con mas diferencia (placas, brillos)
MIN_PIXELS = 25
MAX_ERROR = 26.0  # error maximo (media recortada RGB 0..255) para aceptar
CANDIDATE_ERROR = 34.0  # error maximo para votar por un heroe
CANDIDATE_MARGIN = 4.0  # margen minimo con el segundo heroe para votar
MIN_MARGIN = 6.0  # diferencia minima con el segundo heroe
MIN_STD = 8.0  # contraste minimo del retrato; los slots vacios no lo superan
OWN_STRIP = 3  # ancho de las tiras de color del retrato propio
OWN_Y0, OWN_Y1 = 4, 25
STRIP_MIN = 0.5
# marco cuadrado del retrato propio (esquinas superiores del slot)
BANNER_PAD = 4  # tamano de la esquina exterior, en px de 1920
BANNER_IN = 8  # tamano de la esquina interior, en px de 1920
BANNER_BIAS = 48.0  # tono calido/frio maximo que cuenta como color de equipo
BANNER_WEIGHT = 0.5  # peso del tono apagado frente al color saturado
BANNER_MIN = 0.35  # puntuacion minima del slot para aceptarlo como propio
BANNER_MARGIN = 0.15  # diferencia minima con el segundo slot
# retratos muertos: gris con numero rojo de reaparicion
GRAY_MAX_CHROMA = 18.0  # croma maxima (RGB max-min) de un retrato en gris
NCC_MIN = 0.65  # correlacion normalizada minima en gris
NCC_MARGIN = 0.10  # diferencia minima con el segundo heroe en gris
NCC_TRIM = 0.70
RED_MIN = 90.0  # pixeles rojos del numero de reaparicion que se ignoran
RED_RATIO = 1.30
MIN_PORTRAITS = 4  # retratos validos para considerar que hay HUD en pantalla
SCORE_BOXES = ((855, 44, 50, 24), (1015, 44, 50, 24))  # marcador azul / ambar
SCORE_MIN = 0.55
WDA_EXCLUDEFROMCAPTURE = 0x00000011  # Windows 10 2004+: la ventana no sale en capturas

_TEMPLATES: list[dict] | None = None


# --------------------------------------------------------------- utilidades
def _local_path(uri: Any) -> str:
    text = str(uri or "").strip()
    if not text:
        return ""
    if text.lower().startswith("file:"):
        from PySide6.QtCore import QUrl

        return str(QUrl(text).toLocalFile() or "")
    return text


def _rgba_scaled(image: Any, width: int, height: int) -> bytes:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage

    scaled = image.scaled(
        width, height, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    ).convertToFormat(QImage.Format.Format_RGBA8888)
    return bytes(scaled.constBits())


def _mask_indices() -> list[int]:
    return [y * T_W + x for y in range(MASK_Y0, MASK_Y1) for x in range(MASK_X0, MASK_X1)]


_MASK = tuple(_mask_indices())


# -------------------------------------------------------------- plantillas
def templates() -> list[dict]:
    """Artes de heroes listos para comparar (se cargan una sola vez).

    Cada heroe aporta hasta tres plantillas: card, gloat y critical. Dos
    archivos identicos (mismo contenido) solo cuentan una vez.
    """
    global _TEMPLATES
    if _TEMPLATES is not None:
        return _TEMPLATES
    from PySide6.QtGui import QImage

    from services import gallery

    try:
        heroes = list(gallery.heroes())
    except Exception as err:  # noqa: BLE001 - sin catalogo no hay lectura
        log.info("sin catalogo de heroes para leer la pantalla: %s", err)
        heroes = []
    # Los heroes con mas arte local van primero: si dos comparten carta (Kali y
    # Vyper), se conserva el que tiene el catalogo mas completo.
    richness = ("minimap", "top", "critical", "gloat", "background", "name", "small")
    heroes.sort(key=lambda h: sum(1 for key in richness if h.get(key)), reverse=True)
    seen_hashes: set[str] = set()
    out: list[dict] = []
    for hero in heroes:
        hid = int(hero.get("id") or 0)
        if hid <= 0:
            continue
        for variant in VARIANT_KEYS:
            path = _local_path(hero.get(variant) or "")
            if not path or not Path(path).is_file():
                continue
            try:
                digest = hashlib.md5(Path(path).read_bytes()).hexdigest()
            except OSError:
                continue
            if digest in seen_hashes:
                continue
            img = QImage(path)
            if img.isNull():
                continue
            raw = _rgba_scaled(img, T_W, T_H)
            pixels: list[tuple[int, int, int, int]] = []
            gray: list[tuple[int, float]] = []
            for idx in _MASK:
                base = idx * 4
                if raw[base + 3] >= ALPHA_MIN:
                    r, g, b = raw[base], raw[base + 1], raw[base + 2]
                    pixels.append((idx, r, g, b))
                    gray.append((idx, (r + g + b) / 3.0))
            if len(pixels) < MIN_PIXELS:
                continue
            seen_hashes.add(digest)
            out.append(
                {
                    "hero_id": hid,
                    "name": str(hero.get("name") or ""),
                    "variant": variant,
                    "pixels": pixels,
                    "gray": gray,
                }
            )
    _TEMPLATES = out
    return out


# ---------------------------------------------------------------- captura
def capture_top_bar() -> dict | None:
    """Captura la banda superior de la pantalla principal (solo Qt)."""
    try:
        from PySide6.QtGui import QGuiApplication

        if QGuiApplication.instance() is None:
            return None
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return None
        full = screen.grabWindow(0)
        if full is None or full.isNull():
            return None
        width, height = int(full.width()), int(full.height())
        if width < 640 or height < 360:
            return None
        scale = min(width / REF_W, height / REF_H)
        offset_x = max(0.0, (width - REF_W * scale) / 2.0)
        band_h = max(1, min(height, int(round(BAND_H * scale))))
        band = full.copy(0, 0, width, band_h)
        if band.isNull():
            return None
        return {"image": band, "scale": scale, "offset_x": offset_x, "offset_y": 0.0}
    except Exception as err:  # noqa: BLE001 - la captura nunca rompe la app
        log.info("no se pudo capturar la barra superior: %s", err)
        return None


def exclude_from_capture(window_id: Any) -> bool:
    """Excluye una ventana de la captura de pantalla (asi el overlay no se tapa a si mismo)."""
    if sys.platform != "win32":
        return False
    try:
        hwnd = int(window_id)
        if hwnd <= 0:
            return False
        ok = ctypes.windll.user32.SetWindowDisplayAffinity(ctypes.c_void_p(hwnd), WDA_EXCLUDEFROMCAPTURE)
        if not ok:
            log.info("SetWindowDisplayAffinity fallo (error %s)", ctypes.GetLastError())
            return False
        return True
    except Exception as err:  # noqa: BLE001 - sin exclusion la lectura sigue funcionando
        log.info("no se pudo excluir el overlay de la captura: %s", err)
        return False


# ----------------------------------------------------------------- color
def _is_blue(r: int, g: int, b: int) -> bool:
    return b > 140 and b - r > 60 and b - g > 30 and g - r > 5


def _is_amber(r: int, g: int, b: int) -> bool:
    return r > 150 and g > 80 and r - b > 80 and g - b > 20


def _is_red(r: int, g: int, b: int) -> bool:
    return r > RED_MIN and r > g * RED_RATIO and r > b * RED_RATIO


def _strip_shares(image: Any, left: int, top: int, right: int, bottom: int) -> tuple[float, float]:
    """Proporcion de pixeles azul y ambar dentro de un rectangulo."""
    x0 = max(0, int(left))
    y0 = max(0, int(top))
    x1 = min(image.width(), int(right))
    y1 = min(image.height(), int(bottom))
    total = 0
    blue = 0
    amber = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1):
            color = image.pixelColor(x, y)
            r, g, b = color.red(), color.green(), color.blue()
            total += 1
            if _is_blue(r, g, b):
                blue += 1
            elif _is_amber(r, g, b):
                amber += 1
    if total <= 0:
        return 0.0, 0.0
    return blue / total, amber / total


def _team_share(image: Any, left: float, top: float, right: float, bottom: float, team: str) -> float:
    """Puntuacion de una esquina del marco: color saturado + tono calido/frio."""
    x0 = max(0, int(round(left)))
    y0 = max(0, int(round(top)))
    x1 = min(image.width(), int(round(right)))
    y1 = min(image.height(), int(round(bottom)))
    total = 0
    colored = 0
    r_sum = g_sum = b_sum = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            color = image.pixelColor(x, y)
            r, g, b = color.red(), color.green(), color.blue()
            total += 1
            r_sum += r
            g_sum += g
            b_sum += b
            if team == "sapphire":
                if _is_blue(r, g, b):
                    colored += 1
            elif _is_amber(r, g, b):
                colored += 1
    if total <= 0:
        return -1.0
    share = colored / total
    avg_r = r_sum / total
    avg_b = b_sum / total
    bias = (avg_b - avg_r) if team == "sapphire" else (avg_r - avg_b)
    bias = max(0.0, min(1.0, bias / BANNER_BIAS))
    return share + BANNER_WEIGHT * bias


def _slot_banner_score(image: Any, scale: float, offset_x: float, top: float, x_ref: int, team: str) -> float:
    """Puntuacion del marco cuadrado de equipo en las esquinas superiores de un slot."""
    x = offset_x + x_ref * scale
    y = top
    w = SLOT_W * scale
    pad = max(2.0, BANNER_PAD * scale)
    inner = max(3.0, BANNER_IN * scale)
    tl = max(
        _team_share(image, x - pad, y - pad, x + pad, y + pad, team),
        _team_share(image, x + 2.0 * scale, y + 2.0 * scale, x + inner, y + inner, team),
    )
    tr = max(
        _team_share(image, x + w - pad, y - pad, x + w + pad, y + pad, team),
        _team_share(image, x + w - inner, y + 2.0 * scale, x + w - 2.0 * scale, y + inner, team),
    )
    return min(tl, tr)


def _banner(image: Any, scale: float, offset_x: float, offset_y: float, teams: list[str]) -> tuple[int, str]:
    """Devuelve (slot aliado, equipo) del retrato con marco cuadrado de equipo, o (-1, '')."""
    best_slot = -1
    best_team = ""
    best_score = 0.0
    second = 0.0
    for team in teams:
        for i in range(SLOT_COUNT):
            x_ref = ALLY_X0 + i * SLOT_STEP
            score = _slot_banner_score(image, scale, offset_x, offset_y, x_ref, team)
            if score > best_score:
                second = max(second, best_score)
                best_slot, best_team, best_score = i, team, score
            elif score > second:
                second = score
    if best_slot >= 0 and best_score >= BANNER_MIN and (best_score - second) >= BANNER_MARGIN:
        return best_slot, best_team
    return -1, ""


def _highlight(image: Any, scale: float, offset_x: float, offset_y: float, img_h: int) -> tuple[int, str]:
    """Respaldo clasico: tiras laterales azul/ambar a los lados del slot."""
    best_slot = -1
    best_team = ""
    best_share = 0.0
    y0 = int(round(offset_y + OWN_Y0 * scale))
    y1 = min(img_h, int(round(offset_y + OWN_Y1 * scale)))
    strip = max(2, int(round(OWN_STRIP * scale))) + 1
    for i in range(SLOT_COUNT):
        left = int(round(offset_x + (ALLY_X0 + i * SLOT_STEP) * scale))
        right = int(round(offset_x + (ALLY_X0 + i * SLOT_STEP + SLOT_W) * scale))
        bl, al = _strip_shares(image, left - strip, y0, left + 1, y1)
        br, ar = _strip_shares(image, right, y0, right + strip + 1, y1)
        blue = max(bl, br)
        amber = max(al, ar)
        if blue >= STRIP_MIN and blue >= best_share:
            best_slot, best_team, best_share = i, "sapphire", blue
        if amber >= STRIP_MIN and amber > best_share:
            best_slot, best_team, best_share = i, "amber", amber
    return best_slot, best_team


def _team_from_score(image: Any, scale: float, offset_x: float, offset_y: float) -> str:
    """Respaldo: color del marcador (azul = Sapphire, ambar = Amber)."""
    blue = amber = 0.0
    for x_ref, y_ref, w_ref, h_ref in SCORE_BOXES:
        left = int(round(offset_x + x_ref * scale))
        top = int(round(offset_y + y_ref * scale))
        right = left + max(4, int(round(w_ref * scale)))
        bottom = top + max(4, int(round(h_ref * scale)))
        b, a = _strip_shares(image, left, top, right, bottom)
        blue = max(blue, b)
        amber = max(amber, a)
    if blue >= SCORE_MIN and blue > amber:
        return "sapphire"
    if amber >= SCORE_MIN and amber > blue:
        return "amber"
    return ""


# ---------------------------------------------------------------- matching
def _cell_bytes(image: Any, left: int, top: int, width: int, height: int) -> bytes | None:
    if width < 6 or height < 6 or left < 0 or top < 0:
        return None
    if left + width > image.width() or top + height > image.height():
        return None
    crop = image.copy(left, top, width, height)
    if crop.isNull():
        return None
    return _rgba_scaled(crop, T_W, T_H)


def _cell_std(raw: bytes) -> float:
    total = 0.0
    sq = 0.0
    for idx in _MASK:
        base = idx * 4
        luma = (raw[base] + raw[base + 1] + raw[base + 2]) / 3.0
        total += luma
        sq += luma * luma
    n = len(_MASK)
    mean = total / n
    return math.sqrt(max(0.0, sq / n - mean * mean))


def _cell_chroma(raw: bytes) -> float:
    """Croma media del retrato ignorando los pixeles rojos del numero de reaparicion."""
    total = 0.0
    n = 0
    for idx in _MASK:
        base = idx * 4
        r, g, b = raw[base], raw[base + 1], raw[base + 2]
        if _is_red(r, g, b):
            continue
        total += max(r, g, b) - min(r, g, b)
        n += 1
    return total / n if n > 0 else 0.0


def _errors(raw: bytes, tpls: list[dict]) -> list[float]:
    """Error de cada plantilla: media recortada del |RGB| sobre la mascara."""
    out: list[float] = []
    for tpl in tpls:
        pixels = tpl["pixels"]
        vals: list[float] = []
        for idx, tr, tg, tb in pixels:
            base = idx * 4
            vals.append(
                (abs(raw[base] - tr) + abs(raw[base + 1] - tg) + abs(raw[base + 2] - tb)) / 3.0
            )
        vals.sort()
        keep = max(1, int(len(vals) * TRIM_KEEP))
        out.append(sum(vals[:keep]) / keep)
    return out


def _color_match(raw: bytes, tpls: list[dict]) -> tuple[int, str, str, float, float]:
    """Mejor heroe por color: (hero_id, nombre, variante, error, error del segundo)."""
    errs = _errors(raw, tpls)
    per: dict[int, tuple[float, str, str]] = {}
    for tpl, err in zip(tpls, errs):
        hid = tpl["hero_id"]
        cur = per.get(hid)
        if cur is None or err < cur[0]:
            per[hid] = (err, str(tpl["name"]), str(tpl["variant"]))
    order = sorted(per.items(), key=lambda kv: kv[1][0])
    hid, (best, name, variant) = order[0]
    second = order[1][1][0] if len(order) > 1 else 1e9
    return hid, name, variant, best, second


def _gray_match(raw: bytes, tpls: list[dict]) -> tuple[int, str, str, float, float, float] | None:
    """Mejor heroe en gris (correlacion normalizada): (id, nombre, variante, NCC, 2do NCC, MAE)."""
    luma: dict[int, float] = {}
    for idx in _MASK:
        base = idx * 4
        r, g, b = raw[base], raw[base + 1], raw[base + 2]
        if _is_red(r, g, b):
            continue
        luma[idx] = (r + g + b) / 3.0
    n = len(luma)
    if n < MIN_PIXELS:
        return None
    mean_c = sum(luma.values()) / n
    var_c = sum((v - mean_c) ** 2 for v in luma.values())
    per: dict[int, tuple[float, str, str, float]] = {}
    for tpl in tpls:
        tp = [(idx, tv) for idx, tv in tpl["gray"] if idx in luma]
        if len(tp) < MIN_PIXELS:
            continue
        m = len(tp)
        mean_t = sum(tv for _, tv in tp) / m
        var_t = sum((tv - mean_t) ** 2 for _, tv in tp)
        cov = 0.0
        diffs: list[float] = []
        for idx, tv in tp:
            cv = luma[idx]
            cov += (cv - mean_c) * (tv - mean_t)
            diffs.append(abs(cv - tv))
        ncc = cov / (math.sqrt(var_c * var_t) + 1e-6)
        diffs.sort()
        keep = max(1, int(len(diffs) * NCC_TRIM))
        mae = sum(diffs[:keep]) / keep
        cur = per.get(tpl["hero_id"])
        if cur is None or ncc > cur[0]:
            per[tpl["hero_id"]] = (ncc, str(tpl["name"]), str(tpl["variant"]), mae)
    if not per:
        return None
    order = sorted(per.items(), key=lambda kv: kv[1][0], reverse=True)
    hid, (ncc, name, variant, mae) = order[0]
    second = order[1][1][0] if len(order) > 1 else -1.0
    return hid, name, variant, ncc, second, mae


def read_top_bar(capture: Any, tracker: Any = None) -> dict:
    """Reconoce los 12 slots de la barra superior.

    `capture` es lo que devuelve capture_top_bar() o una QImage de la banda.
    Si se pasa `tracker` (HudTracker), devuelve directamente su instantanea.
    """
    from PySide6.QtGui import QImage

    empty: dict = {
        "hud": False,
        "portraits": 0,
        "team": "",
        "highlight_slot": -1,
        "slots": [],
        "error": "",
    }
    image = None
    scale = 1.0
    offset_x = 0.0
    offset_y = 0.0
    try:
        if isinstance(capture, dict):
            image = capture.get("image")
            scale = float(capture.get("scale") or 1.0)
            offset_x = float(capture.get("offset_x") or 0.0)
            offset_y = float(capture.get("offset_y") or 0.0)
        elif isinstance(capture, QImage):
            image = capture
            scale = image.width() / REF_W if image.width() and image.height() else 1.0
        if not isinstance(image, QImage) or image.isNull() or scale <= 0:
            empty["error"] = "captura no valida"
            if tracker is not None:
                return tracker.update(empty)
            return empty
        tpls = templates()
        if not tpls:
            empty["error"] = "sin cartas de heroes en el catalogo local"
            if tracker is not None:
                return tracker.update(empty)
            return empty
        img_h = int(image.height())
        top = int(round(offset_y))
        width = max(6, int(round(SLOT_W * scale)))
        height = max(6, int(round(SLOT_H * scale)))
        slots: list[dict] = []
        valid = 0
        for side, base_x in (("ally", ALLY_X0), ("enemy", ENEMY_X0)):
            for i in range(SLOT_COUNT):
                x_ref = base_x + i * SLOT_STEP
                best_err = 1e9
                second_err = 1e9
                best_hid = 0
                best_name = ""
                best_variant = ""
                best_std = 0.0
                best_chroma = 0.0
                best_gray: tuple[int, str, str, float, float, float] | None = None
                present = False
                for dx in SHIFTS:
                    left = int(round(offset_x + (x_ref + dx) * scale))
                    raw = _cell_bytes(image, left, top, width, min(height, img_h - top))
                    if raw is None:
                        continue
                    std = _cell_std(raw)
                    if std < MIN_STD:
                        continue
                    present = True
                    if std > best_std:
                        best_std = std
                    hid, name, variant, err, second = _color_match(raw, tpls)
                    if err < best_err:
                        best_err = err
                        second_err = second
                        best_hid, best_name, best_variant = hid, name, variant
                        best_chroma = _cell_chroma(raw)
                    if _cell_chroma(raw) <= GRAY_MAX_CHROMA:
                        gray = _gray_match(raw, tpls)
                        if gray is not None and (best_gray is None or gray[3] > best_gray[3]):
                            best_gray = gray
                if not present or best_hid <= 0:
                    slots.append(
                        {
                            "side": side, "index": i, "present": False, "hero_id": 0, "name": "",
                            "error": 999.0, "margin": 0.0, "accepted": False, "std": round(best_std, 1),
                            "dead": False, "variant": "", "ncc": 0.0,
                        }
                    )
                    continue
                margin = second_err - best_err
                accepted = best_err <= MAX_ERROR and margin >= MIN_MARGIN
                dead = False
                ncc = 0.0
                if not accepted:
                    gray_on = best_chroma <= GRAY_MAX_CHROMA
                    gray_hit = (
                        best_gray is not None
                        and best_gray[0] > 0
                        and best_gray[3] >= NCC_MIN
                        and (best_gray[3] - best_gray[4]) >= NCC_MARGIN
                    )
                    if gray_hit:
                        hid, name, variant, gncc, _gsecond, gmae = best_gray
                        best_hid, best_name, best_variant = hid, name, variant
                        best_err, margin, ncc = gmae, 0.0, gncc
                        accepted = True
                        dead = True
                    elif gray_on:
                        # retrato muerto sin coincidencia fiable: no se vota por un heroe dudoso
                        dead = True
                        best_hid, best_name, best_variant = 0, "", ""
                if accepted:
                    valid += 1
                slots.append(
                    {
                        "side": side,
                        "index": i,
                        "present": True,
                        "hero_id": int(best_hid),
                        "name": str(best_name),
                        "error": round(best_err, 1),
                        "margin": round(margin, 1),
                        "accepted": bool(accepted),
                        "std": round(best_std, 1),
                        "dead": bool(dead),
                        "variant": str(best_variant),
                        "ncc": round(ncc, 2),
                    }
                )
        score_team = _team_from_score(image, scale, offset_x, offset_y)
        # Primero el equipo del marcador; si su marco no aparece, se prueba el otro
        # equipo y por ultimo las tiras laterales clasicas.
        own_slot, own_team = -1, ""
        if score_team:
            own_slot, own_team = _banner(image, scale, offset_x, offset_y, [score_team])
        if own_slot < 0:
            other = [t for t in ("sapphire", "amber") if t != score_team]
            own_slot, own_team = _banner(image, scale, offset_x, offset_y, other)
        if own_slot < 0:
            strip_slot, strip_team = _highlight(image, scale, offset_x, offset_y, img_h)
            if strip_slot >= 0:
                own_slot, own_team = strip_slot, strip_team
        team = own_team or score_team
        scan = {
            "hud": bool(valid >= MIN_PORTRAITS or own_slot >= 0),
            "portraits": valid,
            "team": team,
            "highlight_slot": own_slot,
            "slots": slots,
            "error": "",
        }
        if tracker is not None:
            return tracker.update(scan)
        return scan
    except Exception as err:  # noqa: BLE001 - la lectura nunca rompe la app
        log.info("error al leer la barra superior: %s", err)
        if tracker is not None:
            return tracker.update(empty)
        empty["error"] = str(err)
        return empty


# ------------------------------------------------------------- estabilizador
class HudTracker:
    """Votos por slot para que el overlay no parpadee entre escaneos."""

    REQUIRED = 2  # escaneos seguidos para aceptar o cambiar un heroe claro
    VOTE_MIN = 3  # votos para rellenar un slot con un candidato dudoso
    VOTE_SHARE = 0.35
    MISS_LIMIT = 3  # escaneos sin HUD para limpiar la alineacion
    SLOTS = SLOT_COUNT * 2

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.votes: list[dict[int, int]] = [dict() for _ in range(self.SLOTS)]
        self.current: list[int] = [0] * self.SLOTS
        self.pending: list[tuple[int, int] | None] = [None] * self.SLOTS
        self.own_slot = -1
        self.team = ""
        self.misses = 0
        self.hud = False

    def _clear_lineup(self) -> None:
        self.votes = [dict() for _ in range(self.SLOTS)]
        self.current = [0] * self.SLOTS
        self.pending = [None] * self.SLOTS
        self.own_slot = -1
        self.team = ""
        self.hud = False

    def _used_elsewhere(self, slot: int, hero_id: int) -> bool:
        return any(i != slot and hid == hero_id for i, hid in enumerate(self.current))

    def _vote(self, slot: int, hero_id: int) -> None:
        self.votes[slot][hero_id] = self.votes[slot].get(hero_id, 0) + 1

    def _strong(self, slot: int, hero_id: int) -> None:
        if self.current[slot] == hero_id:
            self.pending[slot] = None
            return
        prev = self.pending[slot]
        count = prev[1] + 1 if prev and prev[0] == hero_id else 1
        if count < self.REQUIRED:
            self.pending[slot] = (hero_id, count)
            return
        self.pending[slot] = None
        if self._used_elsewhere(slot, hero_id):
            return
        self.current[slot] = hero_id

    def _resolve(self) -> None:
        # primero los slots con votos suficientes; nunca se repite un heroe
        order = []
        for slot in range(self.SLOTS):
            votes = self.votes[slot]
            total = sum(votes.values())
            if total <= 0:
                continue
            best_id, best_count = max(votes.items(), key=lambda kv: (kv[1], -kv[0]))
            if best_count >= self.VOTE_MIN and best_count / total >= self.VOTE_SHARE:
                order.append((best_count, slot, best_id))
        order.sort(reverse=True)
        for _count, slot, hero_id in order:
            if self.current[slot] == hero_id:
                continue
            if self.current[slot] == 0 and not self._used_elsewhere(slot, hero_id):
                self.current[slot] = hero_id

    def update(self, scan: Any) -> dict:
        if not isinstance(scan, dict) or not scan.get("hud"):
            self.misses += 1
            if self.misses >= self.MISS_LIMIT and (any(self.current) or self.own_slot >= 0 or self.team):
                self._clear_lineup()
            return self.snapshot()
        self.misses = 0
        self.hud = True
        for slot in scan.get("slots") or []:
            if not isinstance(slot, dict) or not slot.get("present"):
                continue
            side = slot.get("side")
            try:
                index = int(slot.get("index"))
            except (TypeError, ValueError):
                continue
            if side not in ("ally", "enemy") or not 0 <= index < SLOT_COUNT:
                continue
            k = index if side == "ally" else SLOT_COUNT + index
            hero_id = int(slot.get("hero_id") or 0)
            if hero_id <= 0:
                continue
            if slot.get("dead") and not slot.get("accepted"):
                continue
            try:
                err = float(slot.get("error") or 999.0)
                margin = float(slot.get("margin") or 0.0)
            except (TypeError, ValueError):
                err, margin = 999.0, 0.0
            if slot.get("accepted"):
                self._vote(k, hero_id)
                self._strong(k, hero_id)
            elif err <= CANDIDATE_ERROR and margin >= CANDIDATE_MARGIN:
                self._vote(k, hero_id)
        self._resolve()
        try:
            own = int(scan.get("highlight_slot", -1))
        except (TypeError, ValueError):
            own = -1
        if 0 <= own < SLOT_COUNT:
            self.own_slot = own
            team = str(scan.get("team") or "")
            if team:
                self.team = team
        elif scan.get("team") and not self.team:
            self.team = str(scan.get("team"))
        return self.snapshot()

    def snapshot(self) -> dict:
        hero_id = self.current[self.own_slot] if 0 <= self.own_slot < self.SLOTS else 0
        allies = [hid for hid in self.current[:SLOT_COUNT] if hid > 0 and hid != hero_id]
        enemies = [hid for hid in self.current[SLOT_COUNT:] if hid > 0]
        return {
            "hud": bool(self.hud),
            "hero_id": int(hero_id),
            "team": self.team,
            "allies": allies,
            "enemies": enemies,
            "ally_slots": list(self.current[:SLOT_COUNT]),
            "enemy_slots": list(self.current[SLOT_COUNT:]),
            "own_slot": self.own_slot,
        }
