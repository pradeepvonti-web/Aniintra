import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from services.api.main import create_app, seed
from services.api.store import connect, pets, scope


@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="Needs disposable PostgreSQL ani_ci database"
)
def test_pg():
    db = connect()
    assert db.url.database == "ani_ci" and db.dialect.name == "postgresql"
    keys = seed(db, "isolated-integration-fixture")
    with db.begin() as c:
        assert not c.execute(select(pets)).all()
        scope(c, "B")
        assert {r.tenant for r in c.execute(select(pets))} == {"B"}
    client = TestClient(create_app(db), headers={"Authorization": "Bearer " + keys["A"]})
    assert client.get("/v1/pets/max-B/export").status_code == 404
    assert client.get("/v1/pets/max-A/export").status_code == 200
    with db.begin() as c:
        scope(c, "B")
        assert not c.scalar(select(pets.c.id).where(pets.c.id == "max-A"))
    from services.api.store import audit

    with db.begin() as c:
        scope(c, "A")
        assert c.scalar(select(audit.c.id).where(audit.c.status == 404))
        scope(c, "B")
        assert not c.scalar(select(audit.c.id))
