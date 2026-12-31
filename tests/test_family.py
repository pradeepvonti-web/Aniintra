from fastapi.testclient import TestClient
from sqlalchemy import text

from services.api.main import create_app, seed
from services.api.store import connect


def test_family(tmp_path):
    db = connect("sqlite:///" + str(tmp_path / "family.db"))
    keys = seed(db, "local")
    client = TestClient(create_app(db))

    def login(key):
        client.headers["Authorization"] = "Bearer " + key

    other = client.post("/v1/households").json()["key"]
    login(other)
    target = client.get("/v1/me").json()["account"]
    login(keys["A"])
    url = "/v1/pets/max-A"
    p = {"name": "Max", "species": "Dog", "age": 8, "breed": "Golden", "cap": 27500, "version": 1}
    assert client.patch(url, json=p).status_code == 200
    assert client.patch(url, json=p).status_code == 409
    data = {"kind": "Expense", "note": "Reserve", "due": client.get(url + "/today").json()["date"]}
    for i, cents in enumerate([2900, 9500, 6200, 3000, 4800, 2400, 18500]):
        row = {**data, "cents": cents}
        if i == 6:
            row["kind"] = "Claim follow-up"
        r = client.post(url + "/events", json=row, headers={"Idempotency-Key": str(i)})
        if i == 5:
            edit = url + "/events/" + r.json()["id"]
    assert client.get(url + "/today").json()["remaining"] == -1300
    patch = {**data, "cents": 0, "version": 1}
    assert client.patch(edit, json=patch).status_code == 200
    assert client.patch(edit, json=patch).status_code == 409
    assert client.get(url + "/today").json()["remaining"] == 1100
    for revoke in [True, False]:
        invite = client.post(
            "/v1/invites", json={"pet": "max-A", "account": target, "hours": 1}
        ).json()
        accept = "/v1/invites/" + invite["id"] + "/accept"
        assert client.post(accept).status_code == 403
        login(other)
        assert client.patch(edit, json=patch).status_code == 404
        sitter = client.post(accept).json()["key"]
        assert client.post(accept).status_code == 403
        login(sitter)
        assert "spent" not in client.get(url + "/today").json()
        assert client.get(url + "/export").status_code == 403
        login(keys["A"])
        if revoke:
            assert client.delete("/v1/invites/" + invite["id"]).status_code == 200
        else:
            with db.begin() as c:
                c.execute(text("update invitations set expires=0"))
        login(sitter)
        assert client.get(url + "/today").status_code == 401
        login(keys["A"])
    with db.connect() as c:
        assert c.scalar(text("select count(*) from access_log where status=404")) >= 1


def test_verified_identity(tmp_path, monkeypatch):
    import time

    import jwt
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key = tmp_path / "public.pem"
    key.write_bytes(
        private.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    for k, v in {
        "OIDC_ISSUER": "https://issuer.invalid",
        "OIDC_AUDIENCE": "ani-api",
        "OIDC_PUBLIC_KEY_FILE": str(key),
    }.items():
        monkeypatch.setenv(k, v)
    db = connect("sqlite:///" + str(tmp_path / "oauth.db"))
    seed(db, "test")
    client = TestClient(create_app(db))

    def get(**kw):
        claims = {
            "iss": "https://issuer.invalid",
            "aud": "ani-api",
            "iat": int(time.time()),
            "exp": int(time.time()) + 300,
            "sub": "fixture",
            "tenant": "A",
        }
        token = jwt.encode({**claims, **kw}, private, algorithm="RS256")
        return client.get("/v1/pets", headers={"Authorization": "Bearer " + token})

    assert get().json() == []
    assert (
        get(aud="wrong").status_code
        == get(exp=1).status_code
        == get(iss="wrong").status_code
        == 401
    )


def test_signout(tmp_path):
    db = connect("sqlite:///" + str(tmp_path / "session.db"))
    keys = seed(db, "fixture")
    c = TestClient(create_app(db), headers={"Authorization": "Bearer " + keys["A"]})
    c.headers["Authorization"] = "Bearer " + c.post("/v1/sessions").json()["key"]
    assert c.get("/v1/me").is_success
    assert c.delete("/v1/sessions").is_success
    assert c.get("/v1/me").status_code == 401
