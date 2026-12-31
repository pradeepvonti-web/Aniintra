from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from services.api.main import create_app, seed
from services.api.store import connect, ledger, outbox


def test_household_journey(tmp_path):
    db = connect("sqlite:///" + str(tmp_path / "test.db"))
    keys = seed(db, "test-only")
    assert seed(db, "test-only") == keys
    client = TestClient(create_app(db))

    def auth(who):
        client.headers["Authorization"] = "Bearer " + keys[who]

    assert client.get("/v1/pets").status_code == 401
    auth("A")
    pet = client.get("/v1/pets").json()[0]
    pid = pet["id"]
    url = f"/v1/pets/{pid}"
    assert pet["name"] == "Max"
    item = {"kind": "Food refill", "due": date.today().isoformat(), "note": "Pantry", "cents": 4800}
    r = client.post(url + "/events", json=item, headers={"Idempotency-Key": "refill-1"})
    assert r.status_code == 200, r.text
    event = r.json()["id"]
    assert (
        client.post(url + "/events", json=item, headers={"Idempotency-Key": "refill-1"}).json()[
            "id"
        ]
        == event
    )
    assert (
        client.post(
            url + "/events", json={**item, "cents": 1}, headers={"Idempotency-Key": "refill-1"}
        ).status_code
        == 409
    )
    assert client.get(url + "/today").json()["planned"] == 4800
    action = url + "/events/" + event + "/complete"
    auth("B")
    assert client.get("/v1/pets").json()[0]["name"] == "Max"
    assert client.get(url + "/export").status_code == 404
    assert client.get(url + "/today").status_code == 404
    assert client.post(action, json={"version": 1}).status_code == 404
    auth("sitter")
    assert client.get(url + "/export").status_code == 403
    assert "cents" not in client.get(url + "/today").text
    assert client.post(action, json={"version": 1}).status_code == 403
    auth("A")
    assert client.post(action, json={"version": 2}).status_code == 409
    for _ in range(2):
        assert client.post(action, json={"version": 1}).status_code == 200
    assert client.get(url + "/today").json()["spent"] == 4800
    assert client.get(url + "/today").json()["planned"] == 0
    assert client.get(url + "/export").json()["records"][0]["done"]
    with db.connect() as con:
        for table in [ledger, outbox]:
            q = select(func.count()).select_from(table)
            if table is outbox:
                q = q.where(table.c.kind == "event.completed")
            assert con.scalar(q) == 1
