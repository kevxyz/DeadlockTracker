"""Tests de modelos de lista y del viewmodel de Historial (paginacion, filtros, debounce)."""
from __future__ import annotations

from conftest import ACCOUNT, wait_state
from data import database
from data.models import HeroListModel, MatchListModel


def _model(db_path) -> MatchListModel:
    model = MatchListModel(db_path=db_path)
    model.set_account(ACCOUNT)
    model.set_filter(database.MatchFilter())
    model.reload()
    return model


def test_match_list_model_pagina_de_60_en_60(synth_db):
    model = _model(synth_db)
    total = model.total()
    assert total == 480
    assert model.rowCount() == database.PAGE_SIZE
    assert model.canFetchMore(model.index(-1, -1))
    model.fetchMore(model.index(-1, -1))
    assert model.rowCount() == database.PAGE_SIZE * 2
    row = model.row_at(0)
    assert row is not None and row["matchId"] > 0
    for key in ("heroName", "resultText", "kdaText", "soulsText", "durationText", "dateText"):
        assert key in row
    model.close()


def test_match_list_model_roles_de_qml(synth_db):
    model = _model(synth_db)
    roles = {bytes(v).decode() for v in model.roleNames().values()}
    required = {"matchId", "heroName", "art", "accent", "won", "resultText", "modeLabel",
                "dateText", "timeText", "kills", "deaths", "assists", "kdaText", "soulsText",
                "durationText", "abandoned"}
    assert required <= roles
    index = model.index(0, 0)
    first_role = min(model.roleNames())
    assert model.data(index, first_role) == model.row_at(0)["matchId"]
    model.close()


def test_match_list_model_filtros_y_orden(synth_db):
    hero_ids = [r[0] for r in database.connect(synth_db).execute("SELECT DISTINCT hero_id FROM matches")]
    hero = hero_ids[0]
    model = MatchListModel(db_path=synth_db)
    model.set_account(ACCOUNT)
    model.set_filter(database.MatchFilter(hero_id=hero))
    model.reload()
    assert 0 < model.total() < 480
    assert all(model.row_at(i)["heroId"] == hero for i in range(model.rowCount()))

    model.set_filter(database.MatchFilter(result="win"))
    model.reload()
    expected_wins = database.connect(synth_db).execute(
        "SELECT COUNT(*) FROM matches WHERE won = 1").fetchone()[0]
    assert model.total() == expected_wins
    assert all(model.row_at(i)["won"] == 1 for i in range(model.rowCount()))

    model.set_filter(database.MatchFilter(result="loss", sort="souls"))
    model.reload()
    souls = [model.row_at(i)["netWorth"] for i in range(model.rowCount())]
    assert souls == sorted(souls, reverse=True)
    assert all(model.row_at(i)["won"] == 0 for i in range(model.rowCount()))

    model.set_filter(database.MatchFilter(mode=(4, 4)))
    model.reload()
    assert all(model.row_at(i)["modeLabel"] for i in range(model.rowCount()))
    model.close()


def test_match_list_model_busqueda_por_heroe(synth_db):
    model = _model(synth_db)
    name = model.row_at(0)["heroName"]
    model.set_filter(database.MatchFilter(search=name[:4].lower()))
    model.reload()
    assert model.total() >= 1
    assert all(name[:4].lower() in model.row_at(i)["heroName"].lower() for i in range(model.rowCount()))
    model.close()


def test_hero_list_model_reemplaza_filas():
    model = HeroListModel()
    rows = [
        {"heroId": 1, "name": "Haze", "key": "haze", "accent": "#f2a33a", "art": "", "games": 10,
         "wins": 6, "losses": 4, "winRate": 0.6, "winRateText": "60.0%", "kda": 2.5, "kdaText": "2.50",
         "kText": "6", "dText": "4", "aText": "9", "soulsText": "1.2k spm", "form": "steady"},
    ]
    changes = []
    model.rowsInserted.connect(lambda *_: changes.append("inserted"))
    model.set_rows(rows)
    assert model.rowCount() == 1
    roles = {bytes(v).decode(): k for k, v in model.roleNames().items()}
    assert model.data(model.index(0, 0), roles["name"]) == "Haze"
    assert model.data(model.index(0, 0), roles["winRateText"]) == "60.0%"
    model.set_rows(rows * 2)
    assert model.rowCount() == 2


def test_history_vm_carga_paginada_y_filtros(qtbot, app_vm, synth_db):
    from viewmodels.history_vm import HistoryVM

    vm = HistoryVM(app_vm, db_path=str(synth_db))
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    assert vm.total == 480
    assert "480" in vm.totalText
    assert vm.model.rowCount() == 60

    vm.loadMore()
    qtbot.waitUntil(lambda: vm.model.rowCount() >= 120, timeout=3000)

    vm.setResultIndex(1)  # ganadas
    qtbot.waitUntil(lambda: vm.state == "ready" and vm.model.rowCount() <= 60 and vm.total < 480, timeout=4000)
    assert all(vm.model.row_at(i)["won"] == 1 for i in range(vm.model.rowCount()))
    assert vm.hasFilters

    vm.clearFilters()
    qtbot.waitUntil(lambda: vm.state == "ready" and vm.total == 480, timeout=4000)

    vm.setSearchText("zzzz-no-existe")
    qtbot.waitUntil(lambda: vm.state in ("empty", "ready") and vm.state == "empty", timeout=4000)
    assert vm.model.rowCount() == 0
    vm.close()


def test_history_vm_debounce_50ms(qtbot, app_vm, synth_db):
    from viewmodels.history_vm import HistoryVM

    vm = HistoryVM(app_vm, db_path=str(synth_db))
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    # Varias pulsaciones seguidas: solo debe recargar una vez con el texto final.
    name = vm.model.row_at(0)["heroName"]
    assert any(r["label"].startswith(name + " (") for r in vm.heroOptions)
    vm.setSearchText(name[:3].lower())
    vm.setSearchText(name[:4].lower())
    vm.setSearchText(name.lower())
    assert vm.state == "ready"  # aun no ha vencido el debounce de 50 ms
    qtbot.waitUntil(lambda: vm.searchText == name.lower() and vm.state == "ready" and vm.model.total() < 480, timeout=4000)
    assert vm.searchText == name.lower()
    assert vm.model.rowCount() >= 1
    assert all(vm.model.row_at(i)["heroName"] == name for i in range(vm.model.rowCount()))
    vm.clearFilters()
    qtbot.waitUntil(lambda: vm.state == "ready" and vm.total == 480, timeout=4000)
    vm.close()


def test_history_vm_base_vacia_estado_empty(qtbot, app_vm, tmp_path):
    from conftest import build_db
    from viewmodels.history_vm import HistoryVM

    db = tmp_path / "empty.db"
    build_db(db, count=0)
    vm = HistoryVM(app_vm, db_path=str(db))
    vm.enter()
    assert wait_state(qtbot, vm) == "empty"
    assert vm.model.rowCount() == 0
    vm.close()


def test_match_list_model_incluye_plantilla_y_apply_rosters(synth_db):
    conn = database.connect(synth_db)
    try:
        match_id = conn.execute("SELECT match_id FROM matches WHERE account_id=? LIMIT 1", (ACCOUNT,)).fetchone()[0]
        database.save_match_players(conn, match_id, [
            {"account_id": ACCOUNT, "hero_id": 1, "team": "Team0", "kills": 5, "deaths": 2, "assists": 3, "net_worth": 30000},
            {"account_id": 777, "hero_id": 2, "team": "Team0", "kills": 1, "deaths": 4, "assists": 0, "net_worth": 9000},
        ])
        database.save_player_profiles(conn, {ACCOUNT: {"name": "Me", "avatar_url": ""}, 777: {"name": "Mate", "avatar_url": ""}})
    finally:
        conn.close()
    model = _model(synth_db)
    row = next(model.row_at(i) for i in range(model.rowCount()) if model.row_at(i)["matchId"] == match_id)
    assert row["hasPlayers"] == 1
    assert [p["name"] for p in row["players"]] == ["Me", "Mate"]
    assert row["players"][0]["isMe"] is True
    assert row["players"][0]["teamTitle"] == "Hidden King"
    assert "avatar" in row["players"][0] and "heroArt" in row["players"][0]

    # apply_rosters actualiza una fila que llego sin plantilla y emite dataChanged
    changed = []
    model.dataChanged.connect(lambda *_: changed.append(1))
    target = model.row_at(1)
    assert target["hasPlayers"] == 0
    model.apply_rosters({target["matchId"]: [{"accountId": 5, "name": "Late", "avatar": "", "teamTitle": "Archmother"}]})
    assert model.row_at(1)["hasPlayers"] == 1
    assert model.row_at(1)["players"][0]["name"] == "Late"
    assert changed
    model.close()
