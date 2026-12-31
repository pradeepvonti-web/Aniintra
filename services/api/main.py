import hashlib
import hmac
import json
import os
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from .store import accounts, connect, events, ledger, migrate, outbox, pets, scope


def hashstr(s):
    return hashlib.sha256(s.encode()).hexdigest()


def uid():
    return str(uuid4())


def emit(c, t, kind, key, v=1):
    c.execute(
        outbox.insert().values(
            tenant=t,
            id=uid(),
            kind=kind,
            body={"aggregate_id": key, "version": v},
            created_at=datetime.now(UTC).isoformat(),
        )
    )


def seed(db, secret):
    migrate(db)
    keys = {}
    with db.begin() as c:
        for name, t in (("A", "A"), ("B", "B"), ("sitter", "A")):
            scope(c, t)
            key = hmac.new(secret.encode(), name.encode(), "sha256").hexdigest()
            keys[name] = key
            if not c.scalar(select(accounts.c.role).where(accounts.c.digest == hashstr(key))):
                c.execute(
                    accounts.insert().values(
                        digest=hashstr(key),
                        tenant=t,
                        role="sitter" if name == "sitter" else "owner",
                        pet="max-" + t if name == "sitter" else None,
                    )
                )
            if not c.scalar(select(pets.c.id).where(pets.c.tenant == t, pets.c.id == "max-" + t)):
                c.execute(
                    pets.insert().values(
                        tenant=t,
                        id="max-" + t,
                        name="Max",
                        species="Dog",
                        breed="Golden retriever" if t == "A" else "Mix",
                        age=7,
                        cap=30000,
                    )
                )
                emit(c, t, "pet.created", "max-" + t)
    return keys


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Pet(Input):
    name: str = Field(min_length=1, max_length=60)
    breed: str = Field(default="Unknown", max_length=80)
    species: str = Field(min_length=1, max_length=30)
    age: int = Field(ge=0, le=150)
    cap: int = Field(default=0, ge=0, le=100000000)


class Entry(Input):
    kind: Literal[
        "Food refill",
        "Vet visit",
        "Vaccine review",
        "Prescription review",
        "Claim follow-up",
        "Observation",
        "Activity",
        "Expense",
        "Care box",
        "Sample request",
    ]
    note: str = Field(min_length=1, max_length=500)
    cents: int = Field(ge=0, le=100000000, strict=True)
    due: date


class Version(Input):
    version: int = Field(gt=0)


def create_app(db):
    api = FastAPI(title="Aniintra local care", version="0.1.0")

    @api.middleware("http")
    async def private(req, call_next):
        res = await call_next(req)
        res.headers["Cache-Control"] = "no-store"
        return res

    @api.get("/health/live")
    def live():
        return {"status": "ok"}

    @api.get("/health/ready")
    def ready():
        with db.connect() as c:
            return {"schema": c.scalar(text("SELECT max(version) FROM revisions"))}

    def auth(authorization: str = Header(default="")):
        with db.begin() as c:
            a = (
                c.execute(
                    select(accounts).where(
                        accounts.c.digest == hashstr(authorization.removeprefix("Bearer "))
                    )
                )
                .mappings()
                .first()
            )
            if not a or not authorization.startswith("Bearer "):
                raise HTTPException(401)
            scope(c, a.tenant)
            yield c, a

    def owner(a):
        if a.role != "owner":
            raise HTTPException(403)

    def pet(c, a, pid):
        p = (
            c.execute(select(pets).where(pets.c.tenant == a.tenant, pets.c.id == pid))
            .mappings()
            .first()
        )
        if not p or (a.pet and a.pet != pid):
            raise HTTPException(404)
        return dict(p)

    @api.get("/v1/pets")
    def listing(ctx=Depends(auth)):
        c, a = ctx
        q = select(pets).where(pets.c.tenant == a.tenant)
        if a.pet:
            q = q.where(pets.c.id == a.pet)
        return [
            {k: v for k, v in r.items() if k != "tenant" and (not a.pet or k != "cap")}
            for r in c.execute(q.order_by(pets.c.name, pets.c.id)).mappings()
        ]

    @api.post("/v1/pets")
    def add(p: Pet, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        key = uid()
        c.execute(pets.insert().values(tenant=a.tenant, id=key, **p.model_dump()))
        emit(c, a.tenant, "pet.created", key)
        return {"id": key}

    @api.post("/v1/pets/{pid}/events")
    def log(
        pid: str,
        item: Entry,
        ctx=Depends(auth),
        idempotency_key: str = Header(min_length=1, max_length=100),
    ):
        c, a = ctx
        owner(a)
        pet(c, a, pid)
        key = uid()
        fp = hashstr(json.dumps([pid, item.model_dump(mode="json")], sort_keys=True))
        try:
            with c.begin_nested():
                c.execute(
                    events.insert().values(
                        tenant=a.tenant,
                        id=key,
                        pet=pid,
                        **item.model_dump(),
                        version=1,
                        done=False,
                        request_key=idempotency_key,
                        fingerprint=fp,
                    )
                )
        except IntegrityError:
            row = (
                c.execute(
                    select(events).where(
                        events.c.tenant == a.tenant, events.c.request_key == idempotency_key
                    )
                )
                .mappings()
                .first()
            )
            if not row or row.fingerprint != fp:
                raise HTTPException(409)
            return {"id": row.id}
        emit(c, a.tenant, "event.created", key)
        return {"id": key}

    @api.post("/v1/pets/{pid}/events/{eid}/complete")
    def complete(pid: str, eid: str, v: Version, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        pet(c, a, pid)
        where = (events.c.tenant == a.tenant, events.c.pet == pid, events.c.id == eid)
        row = c.execute(
            events.update()
            .where(*where, events.c.done.is_(False), events.c.version == v.version)
            .values(done=True, version=v.version + 1)
            .returning(events.c.kind, events.c.cents)
        ).first()
        if not row:
            old = c.execute(select(events.c.done, events.c.version).where(*where)).first()
            if not old:
                raise HTTPException(404)
            if not old.done or old.version != v.version + 1:
                raise HTTPException(409)
        else:
            if row.cents and row.kind != "Claim follow-up":
                c.execute(ledger.insert().values(tenant=a.tenant, id=eid, cents=row.cents))
            emit(c, a.tenant, "event.completed", eid, v.version + 1)
        return {"done": True}

    def records(c, a, pid):
        q = (
            select(events)
            .where(events.c.tenant == a.tenant, events.c.pet == pid)
            .order_by(events.c.due, events.c.id)
        )
        return [
            {
                k: v
                for k, v in r.items()
                if k in ("id", "kind", "note", "due", "cents", "version", "done")
            }
            for r in c.execute(q).mappings()
        ]

    @api.get("/v1/pets/{pid}/today")
    def today(pid: str, ctx=Depends(auth)):
        c, a = ctx
        p = pet(c, a, pid)
        entries = records(c, a, pid)
        now = datetime.now(ZoneInfo(os.getenv("HOUSEHOLD_TZ", "America/New_York"))).date()
        if a.pet:
            return {
                "tasks": [
                    {"kind": e["kind"], "due": e["due"]}
                    for e in entries
                    if not e["done"] and e["kind"] in ("Food refill", "Activity")
                ]
            }
        month = [
            e
            for e in entries
            if e["due"].replace(day=1) == now.replace(day=1) and e["kind"] != "Claim follow-up"
        ]
        return {
            "tasks": entries,
            "through": now + timedelta(days=7),
            "date": now,
            "cap": p["cap"],
            "spent": sum(e["cents"] for e in month if e["done"]),
            "planned": sum(e["cents"] for e in month if not e["done"]),
        }

    @api.get("/v1/pets/{pid}/export")
    def export(pid: str, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        p = pet(c, a, pid)
        return JSONResponse(
            jsonable_encoder({"schema": 1, "pet": p, "records": records(c, a, pid)}),
            headers={"Content-Disposition": "attachment; filename=aniintra.json"},
        )

    return api


app = create_app(connect())
