import pytest
from sqlalchemy import select

from services.api.store import connect, events, ledger, migrate
from services.api.tools import import_snapshot


def test_migration(tmp_path):
    db = connect("sqlite:///" + str(tmp_path / "temp.db"))
    migrate(db)
    row = {"type": "Expense", "cost": 48, "done": True, "date": "2026-12-31", "note": "Food"}
    animal = {
        "name": "Nina",
        "species": "Cat",
        "age": 1,
        "records": [row, row, {**row, "type": "Claim follow-up", "cost": 185}],
    }
    assert import_snapshot(db, "A", animal)["status"] == "dry run"
    with db.connect() as c:
        assert not c.execute(select(events)).all()
    assert import_snapshot(db, "A", {"rev": 2, "pets": [animal]}, True)["spent"] == 9600
    assert import_snapshot(db, "A", animal, True)["status"] == "already imported"
    with db.connect() as c:
        assert len(c.execute(select(ledger)).all()) == 2
        assert len(c.execute(select(events)).all()) == 3
    with pytest.raises(ValueError):
        import_snapshot(db, "A", {**animal, "name": "Different"}, True)
    with pytest.raises(ValueError):
        import_snapshot(db, "B", {**animal, "records": [row, {**row, "cost": -5}]}, True)
    with db.connect() as c:
        assert not c.execute(select(events).where(events.c.tenant == "B")).all()


def test_recovery(tmp_path):
    import json
    import sqlite3
    from pathlib import Path

    src = tmp_path / "src.db"
    db = connect("sqlite:///" + str(src))
    migrate(db)
    data = json.loads(Path("tests/fixture.json").read_text())
    data["pets"][0]["records"][0]["done"] = True
    expected = import_snapshot(db, "A", data)
    report = import_snapshot(db, "A", data, True)
    assert report["animals"] == expected["animals"]
    restored = tmp_path / "restore.db"
    with sqlite3.connect(src) as origin, sqlite3.connect(restored) as target:
        origin.backup(target)
    new = connect("sqlite:///" + str(restored))
    assert import_snapshot(new, "A", data, True)["status"] == "already imported"
    with new.connect() as c, db.connect() as source:
        for table in [events, ledger]:
            assert c.execute(select(table)).all() == source.execute(select(table)).all()
        assert c.execute(select(ledger.c.cents)).scalars().all() == [4800]
        assert c.scalar(select(events.c.id)) == report["animals"][0]["rows"][0]["id"]
