"""Pruebas del tab Parches: lectura del feed, clasificacion buff/nerf y viewmodel."""
from __future__ import annotations

from datetime import datetime

import pytest

from conftest import wait_state


def _item(title, date, content, source="steam", link="https://example.com/p"):
    return {
        "source": source,
        "title": title,
        "pub_date": date,
        "link": link,
        "content": content,
    }


FEED = [
    _item("Street Brawl Hotfix - 12-19-2026", "2026-12-20T04:47:53Z",
          '<p>- Bebop: Sticky Bomb - Bonus damage on hit increased from 1% to 1.3%</p>'
          '<p>- Graves: Borrowed Decree - Ghoul health reduced from 180 to 135</p>'
          '<p>- Doorman: Doorway - Cooldown reduced from 45s to 30s</p>'
          '<p>- Abrams: Shoulder Charge - Fixed enemies stunned by the charge not being slowed</p>'
          '<p>- Base health increased by 25</p>', link="https://example.com/1"),
    _item("Holiday Greetings from NYC", "2026-12-10T20:23:21Z",
          "<p>Happy holidays from the team!</p>", link="https://example.com/news"),
    _item(" Minor Update - 11-30-2026 ", "2026-11-30T15:23:43Z",
          '<p>- Mid-Boss: Rejuvenator crystal drop time reduced from 7.5s to 6.5s</p>',
          link="https://example.com/2"),
    _item(" Minor Update - 11-29-2026", "2026-11-30T02:04:28Z",
          '<p>- Warden: Stamina cooldown increased from 4.5s to 5.25s</p>'
          '<p>- Kelvin: Move speed reduced from 6.7m to 6.5m</p>'
          '<p>- Baba: Feed The Birds - Can now melee while casting this</p>',
          link="https://example.com/3"),
    _item(" Minor Update - 11-27-2026", "2026-11-28T02:33:46Z",
          '<p>- Apollo: Riposte - Cooldown reduced from 22s to 20s</p>',
          link="https://example.com/4"),
    _item(" Minor Update - 11-26-2026", "2026-11-26T17:21:48Z",
          '<p>- Haze: Sleep Dagger - Damage changed from 50 to 60</p>',
          link="https://example.com/5"),
    _item(" Minor Update - 11-04-2026", "2026-11-05T05:02:30Z",
          '<p>- Ivy: Kudzu Bomb - Cooldown reduced from 30s to 25s</p>',
          link="https://example.com/6"),
]


def test_parse_feed_toma_los_ultimos_cinco_con_cambios():
    from data import patches

    rows = patches.parse_feed(FEED)
    assert len(rows) == patches.PATCH_LIMIT == 5
    assert [r["dateText"] for r in rows] == [
        "20/12/2026", "30/11/2026", "30/11/2026", "28/11/2026", "26/11/2026",
    ]
    # la noticia sin cambios no cuenta como parche
    assert all("Holiday" not in r["title"] for r in rows)
    assert rows[0]["name"] == "Street Brawl Hotfix"
    assert rows[0]["link"] == "https://example.com/1"
    assert rows[1]["name"] == "Minor Update"
    assert rows[1]["title"] == "Minor Update - 11-30-2026"


def test_parse_patch_agrupa_heroes_y_clasifica_cada_cambio():
    from data import patches

    patch = patches.parse_patch(FEED[0])
    assert patch is not None
    assert [h["name"] for h in patch["buffHeroes"]] == ["Bebop", "Doorman"]
    assert [h["name"] for h in patch["nerfHeroes"]] == ["Graves"]
    assert [h["name"] for h in patch["otherHeroes"]] == ["Abrams"]
    assert patch["heroCount"] == 4
    assert patch["buffs"] == 3 and patch["nerfs"] == 1
    assert patch["fixes"] == 1 and patch["adjusts"] == 0
    assert patch["generalCount"] == 1
    assert patch["generalChanges"][0]["kind"] == "buff"

    bebop = patch["buffHeroes"][0]
    assert bebop["tone"] == "buff" and bebop["total"] == 1
    assert bebop["changes"][0]["kind"] == "buff"
    assert bebop["art"] and bebop["key"] == "bebop"
    graves = patch["nerfHeroes"][0]
    assert graves["tone"] == "nerf"
    assert graves["changes"][0]["text"].startswith("Borrowed Decree")
    abrams = patch["otherHeroes"][0]
    assert abrams["direction"] == "fix" and abrams["changes"][0]["kind"] == "fix"
    assert "Shoulder Charge" in abrams["changes"][0]["text"]


def test_clasificar_buff_nerf_ajuste_y_arreglo():
    from data.patches import classify_change

    assert classify_change("Sticky Bomb - Bonus damage on hit increased from 1% to 1.3%") == "buff"
    assert classify_change("Doorway - Cooldown reduced from 45s to 30s") == "buff"
    assert classify_change("Move speed reduced from 6.7m to 6.5m") == "nerf"
    assert classify_change("Stamina cooldown increased from 4.5s to 5.25s") == "nerf"
    assert classify_change("Ghoul health reduced from 180 to 135") == "nerf"
    assert classify_change("Shoulder Charge - Fixed enemies not being slowed") == "fix"
    assert classify_change("Feed The Birds - Can now melee while casting this") == "buff"
    assert classify_change("No longer grants damage reduction while in the air") == "nerf"
    assert classify_change("Damage changed from 50 to 60") == "adjust"
    assert classify_change("") == "adjust"


def test_parse_patch_devuelve_none_si_no_hay_cambios():
    from data import patches

    assert patches.parse_patch(FEED[1]) is None
    assert patches.parse_patch({"content": "<p>solo texto</p>"}) is None
    assert patches.parse_patch("no es un dict") is None
    assert patches.parse_feed([]) == []


def test_parse_changes_ignora_notas_y_separadores():
    from data.patches import parse_changes

    html = (
        '<p>\\[ Heroes ]</p>'
        '<p>- -- Note: esto es una nota</p>'
        '<p>- </p>'
        '<p>- Haze: Sleep Dagger - Damage changed from 50 to 60</p>'
    )
    changes = parse_changes(html)
    assert len(changes) == 1
    assert changes[0]["hero"] == "Haze"
    assert not changes[0]["general"]


def test_vm_carga_parches_y_selecciona(qtbot, app_vm):
    from data import patches
    from viewmodels.patches_vm import PatchesVM

    rows = patches.parse_feed(FEED)
    vm = PatchesVM(app_vm, loader=lambda force=False: rows)
    assert vm.state == "idle" and vm.patches == []
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    assert len(vm.patches) == 5
    assert vm.selectedIndex == 0
    assert vm.selected["title"] == rows[0]["title"]
    vm.selectPatch(3)
    assert vm.selectedIndex == 3
    assert vm.selected["title"] == rows[3]["title"]
    vm.selectPatch(99)
    assert vm.selectedIndex == 4
    vm.selectPatch(-5)
    assert vm.selectedIndex == 0
    vm.enter()  # ya cargado: no vuelve a pedir datos
    assert vm.state == "ready"


def test_vm_estado_vacio_sin_parches(qtbot, app_vm):
    from viewmodels.patches_vm import PatchesVM

    vm = PatchesVM(app_vm, loader=lambda force=False: [])
    vm.enter()
    assert wait_state(qtbot, vm) == "empty"
    assert vm.patches == [] and vm.selected == {}
    vm.selectPatch(2)
    assert vm.selectedIndex == 0


def test_vm_offline_y_reintento(qtbot, app_vm):
    from data import patches
    from viewmodels.patches_vm import PatchesVM

    rows = patches.parse_feed(FEED)
    calls = {"n": 0}

    def loader(force=False):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("error de red: conexion rechazada")
        return rows

    vm = PatchesVM(app_vm, loader=loader)
    vm.enter()
    assert wait_state(qtbot, vm) == "offline"
    assert "red" in vm.errorText
    vm.reload()
    assert wait_state(qtbot, vm) == "ready"
    assert len(vm.patches) == 5
    assert calls["n"] == 2


def test_vm_refresh_conserva_parches_si_falla(qtbot, app_vm):
    from data import patches
    from viewmodels.patches_vm import PatchesVM

    rows = patches.parse_feed(FEED)
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    state = {"fail": False}

    def loader(force=False):
        if state["fail"]:
            raise RuntimeError("HTTP 500")
        return rows

    vm = PatchesVM(app_vm, loader=loader)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    state["fail"] = True
    vm.refresh()
    qtbot.waitUntil(lambda: bool(toasts), timeout=5000)
    assert vm.state == "ready" and len(vm.patches) == 5
    assert toasts[-1][1] == "error" and "patch" in toasts[-1][0].lower()


def test_servicio_usa_cache_y_cae_a_la_copia_vieja(monkeypatch, synth_db):
    import deadlock_tracker as dt
    from services import cache, patches_service

    cache.clear()
    calls = {"http": 0}

    def fake_http(path, **kwargs):
        calls["http"] += 1
        assert path == "/v2/patches"
        return FEED

    monkeypatch.setattr(dt, "http_get_json", fake_http)
    rows = patches_service.load_patches()
    assert len(rows) == 5 and calls["http"] == 1

    # segunda vez: sale de la cache sin tocar la red
    rows = patches_service.load_patches()
    assert len(rows) == 5 and calls["http"] == 1

    # refresh forzado con la red caida: usa la copia vieja
    def broken_http(path, **kwargs):
        calls["http"] += 1
        raise dt.ApiError("error de red: sin conexion")

    monkeypatch.setattr(dt, "http_get_json", broken_http)
    rows = patches_service.load_patches(force=True)
    assert len(rows) == 5 and calls["http"] == 2

    # sin red y sin cache: propaga el error
    cache.clear()
    with pytest.raises(dt.ApiError):
        patches_service.load_patches()


def test_tab_parches_en_qml_y_navegacion():
    from services.paths import ASSETS_DIR, QML_DIR

    screen = (QML_DIR / "screens" / "PatchesScreen.qml").read_text(encoding="utf-8")
    for marker in (
        "Patches.enter", "Patches.refresh", "Patches.selectPatch", "Patches.openSelected",
        "DLPatchHeroTile", "DLPatchStat", "patchTabs", "screen.buffHeroes",
        "screen.nerfHeroes", "screen.otherHeroes", "screen.activeLines", "Ver nota oficial",
    ):
        assert marker in screen, marker
    tile = (QML_DIR / "components" / "DLPatchHeroTile.qml").read_text(encoding="utf-8")
    for marker in ("arrow-up", "arrow-down", "DLAnimatedImage", "NumberAnimation"):
        assert marker in tile, marker
    main = (QML_DIR / "Main.qml").read_text(encoding="utf-8")
    assert "screens/PatchesScreen.qml" in main and "Ctrl+7" in main and 'qsTr("Parches")' in main
    sidebar = (QML_DIR / "components" / "DLSidebar.qml").read_text(encoding="utf-8")
    assert 'icon: "patches"' in sidebar and 'hint: "Ctrl+6"' in sidebar and 'hint: "Ctrl+7"' in sidebar
    for name in ("patches", "swap"):
        path = ASSETS_DIR / "icons" / f"{name}.svg"
        assert path.is_file() and "<svg" in path.read_text(encoding="utf-8"), name
    from viewmodels.app_vm import NAV_COUNT

    assert NAV_COUNT == 7


def test_traducciones_de_parches_completas():
    from pathlib import Path

    ts = Path("ui/translations/deadlock_en.ts").read_text(encoding="utf-8")
    assert 'type="unfinished"' not in ts
    assert "<translation>Patches</translation>" in ts
    assert "<translation>Buffed</translation>" in ts
    assert "<translation>Nerfed</translation>" in ts
    assert "<translation>Open official notes</translation>" in ts
    assert (Path("ui/translations/deadlock_en.qm").stat().st_size) > 0
