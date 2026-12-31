import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from .identity import principal
from .store import (
    accounts,
    audit,
    connect,
    events,
    history,
    invitations,
    ledger,
    migrate,
    outbox,
    pets,
    scope,
    sessions,
)


def hashstr(s):
    return hashlib.sha256(s.encode()).hexdigest()


def uid():
    return str(uuid4())


def emit(c, t, kind, key, v=1):
    table = pets if kind.startswith("pet.") else events
    item = c.execute(select(table).where(table.c.tenant == t, table.c.id == key)).mappings().one()
    fields = ("species", "age", "cap") if table is pets else ("kind", "due", "cents", "done")
    now = datetime.now(UTC).isoformat()
    c.execute(
        outbox.insert().values(
            tenant=t,
            id=uid(),
            kind=kind,
            body={
                "aggregate_id": key,
                "version": v,
                "animal_id": item.get("pet", key),
                "schema_version": 1,
                "payload": jsonable_encoder({k: item[k] for k in fields}),
            },
            created_at=now,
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
                        expires=int(time.time()) + 86400 if name == "sitter" else None,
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


class Invite(Input):
    account: str = Field(pattern=r"^[a-f0-9]{64}$")
    pet: str
    hours: int = Field(ge=1, le=168)


class PetEdit(Pet, Version):
    pass


class EntryEdit(Entry, Version):
    pass


def public_id(digest):
    return hashstr("member/" + digest)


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

    @api.post("/v1/households")
    def household():
        key = secrets.token_hex(32)
        with db.begin() as c:
            c.execute(accounts.insert().values(tenant=uid(), digest=hashstr(key), role="owner"))
        return {"key": key}

    def auth(request: Request, authorization: str = Header(default="")):
        if not authorization.startswith("Bearer "):
            raise HTTPException(401)
        digest, expires = principal(authorization[7:])
        with db.begin() as c:
            now = int(time.time())
            request.state.session = None
            request.state.expiry = expires
            if authorization.startswith("Bearer session_"):
                session = c.execute(
                    select(sessions).where(sessions.c.digest == digest, sessions.c.expires > now)
                ).first()
                if not session:
                    raise HTTPException(401)
                request.state.session = digest
                request.state.expiry = session.expires
                digest = session.account
            if expires and not c.scalar(
                select(accounts.c.digest).where(accounts.c.digest == digest)
            ):
                c.execute(accounts.insert().values(tenant=uid(), digest=digest, role="owner"))
            a = c.execute(select(accounts).where(accounts.c.digest == digest)).mappings().first()
            if not a or not authorization.startswith("Bearer "):
                raise HTTPException(401)
            scope(c, a.tenant)
            now = int(time.time())
            if a.expires is not None and a.expires <= now:
                raise HTTPException(401)
            if a.invite and not c.scalar(
                select(invitations.c.id).where(
                    invitations.c.tenant == a.tenant,
                    invitations.c.id == a.invite,
                    invitations.c.pet == a.pet,
                    invitations.c.state == "active",
                    invitations.c.expires > now,
                )
            ):
                raise HTTPException(401)
            try:
                with c.begin_nested():
                    yield c, a
            except HTTPException as exc:
                status = exc.status_code
                failure = exc
            else:
                status = 200
                failure = None
            c.execute(
                audit.insert().values(
                    tenant=a.tenant,
                    id=uid(),
                    actor=public_id(a.digest),
                    route=request.method + " " + request.scope["route"].path,
                    status=status,
                    at=datetime.now(UTC).isoformat(),
                )
            )
        if failure:
            raise failure

    @api.post("/v1/sessions")
    def sign_in(request: Request, ctx=Depends(auth)):
        c, a = ctx
        if request.state.session:
            raise HTTPException(403)
        key = "session_" + secrets.token_hex(32)
        expires = min(
            v for v in [int(time.time()) + 3600, a.expires, request.state.expiry] if v is not None
        )
        c.execute(sessions.insert().values(digest=hashstr(key), account=a.digest, expires=expires))
        return {"key": key, "expires": expires}

    @api.delete("/v1/sessions")
    def sign_out(request: Request, ctx=Depends(auth)):
        c, _ = ctx
        if not request.state.session:
            raise HTTPException(403)
        c.execute(sessions.delete().where(sessions.c.digest == request.state.session))
        return {"revoked": True}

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

    @api.get("/v1/me")
    def me(ctx=Depends(auth)):
        _, a = ctx
        return {"account": public_id(a.digest), "role": a.role, "expires": a.expires}

    @api.post("/v1/invites")
    def grant(item: Invite, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        pet(c, a, item.pet)
        if item.account == public_id(a.digest):
            raise HTTPException(422)
        key = uid()
        c.execute(
            invitations.insert().values(
                tenant=a.tenant,
                id=key,
                pet=item.pet,
                account=item.account,
                expires=int(time.time()) + item.hours * 3600,
                state="pending",
            )
        )
        return {"id": a.tenant + "." + key}

    @api.get("/v1/invites")
    def grants(ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        return [
            dict(r, id=a.tenant + "." + r.id)
            for r in c.execute(
                select(invitations).where(
                    invitations.c.tenant == a.tenant,
                    invitations.c.expires > int(time.time()),
                    invitations.c.state != "revoked",
                )
            ).mappings()
        ]

    @api.post("/v1/invites/{code}/accept")
    def accept(code: str, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        t, _, key = code.partition(".")
        if not key or len(t) > 36:
            raise HTTPException(403)
        scope(c, t)
        try:
            grant = c.execute(
                invitations.update()
                .where(
                    invitations.c.tenant == t,
                    invitations.c.id == key,
                    invitations.c.state == "pending",
                    invitations.c.account == public_id(a.digest),
                    invitations.c.expires > int(time.time()),
                )
                .values(state="active")
                .returning(invitations.c.pet, invitations.c.expires)
            ).first()
            if not grant:
                raise HTTPException(403)
            token = secrets.token_hex(32)
            c.execute(
                accounts.insert().values(
                    tenant=t,
                    digest=hashstr(token),
                    role="sitter",
                    pet=grant.pet,
                    invite=key,
                    expires=grant.expires,
                )
            )
            return {"key": token}
        finally:
            scope(c, a.tenant)

    @api.delete("/v1/invites/{code}")
    def revoke(code: str, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        t, _, key = code.partition(".")
        if (
            t != a.tenant
            or not c.execute(
                invitations.update()
                .where(invitations.c.tenant == a.tenant, invitations.c.id == key)
                .values(state="revoked")
            ).rowcount
        ):
            raise HTTPException(404)
        return {"revoked": True}

    def revise(c, a, table, where, item):
        old = c.execute(select(table).where(*where).with_for_update()).mappings().first()
        if not old:
            raise HTTPException(404)
        if old.get("done") and (
            item.cents != old.cents or item.kind != old.kind or item.due != old.due
        ):
            raise HTTPException(409, "Posted fields are locked")
        values = item.model_dump()
        values["version"] += 1
        if not c.execute(
            table.update().where(*where, table.c.version == item.version).values(**values)
        ).rowcount:
            raise HTTPException(409, {k: jsonable_encoder(old[k]) for k in values})
        c.execute(
            history.insert().values(
                tenant=a.tenant,
                id=uid(),
                item=old.id,
                actor=public_id(a.digest),
                before=jsonable_encoder({k: old[k] for k in values}),
                at=datetime.now(UTC).isoformat(),
            )
        )
        emit(
            c,
            a.tenant,
            "pet.updated" if table is pets else "event.updated",
            old.id,
            values["version"],
        )
        return {"id": old.id, "version": values["version"]}

    @api.patch("/v1/pets/{pid}")
    def edit_pet(pid: str, item: PetEdit, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        return revise(c, a, pets, (pets.c.tenant == a.tenant, pets.c.id == pid), item)

    @api.patch("/v1/pets/{pid}/events/{eid}")
    def edit_event(pid: str, eid: str, item: EntryEdit, ctx=Depends(auth)):
        c, a = ctx
        owner(a)
        return revise(
            c,
            a,
            events,
            (events.c.tenant == a.tenant, events.c.pet == pid, events.c.id == eid),
            item,
        )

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
            "remaining": p["cap"] - sum(e["cents"] for e in month) if p["cap"] else None,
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
