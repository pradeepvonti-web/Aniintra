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
