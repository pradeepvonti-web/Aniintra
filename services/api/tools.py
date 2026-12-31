"""Offline fixture setup and migration. Never reads the hosted Vetora site."""

import argparse
import json
import os
import secrets
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select

from .main import Entry, Pet, emit, hashstr, seed
from .store import connect, events, imports, ledger, migrate, pets, scope


def cents(value):
    amount = Decimal(str(value)) * 100
    if not amount.is_finite() or amount != amount.to_integral_value() or amount < 0:
        raise ValueError("Review invalid dollar amount")
    return int(amount)


def import_snapshot(db, tenant, snapshot, apply=False):
    rows = snapshot.get("pets", [snapshot])
    if not isinstance(rows, list) or not rows:
        raise ValueError("Missing animals")
    digest = hashstr(json.dumps(rows, sort_keys=True, default=str))
    counts = {"pets": len(rows), "records": 0, "spent": 0, "planned": 0, "claims": 0}
    counts.update(revision=snapshot.get("rev"), digest=digest, animals=[], duplicates=0)
    with db.begin() as c:
        scope(c, tenant)
        previous = c.execute(select(imports).where(imports.c.tenant == tenant)).mappings().first()
        if previous:
            if previous.id != digest:
                raise ValueError("Changed snapshot requires manual reconciliation")
            return {**previous.report, "status": "already imported"}
        for index, p in enumerate(rows):
            info = Pet(
                name=p["name"],
                age=p["age"],
                species=p["species"],
                breed=p.get("breed", "Unknown"),
                cap=cents(p.get("limit", 0)),
            )
            key = str(uuid5(NAMESPACE_URL, f"vetora/{tenant}/{digest}/{index}"))
            pet_report = {
                "index": index,
                "id": key,
                "categories": {},
                "rows": [],
                "planned": 0,
                "spent": 0,
                "claims": 0,
            }
            counts["animals"].append(pet_report)
            seen = set()
            if apply:
                c.execute(pets.insert().values(tenant=tenant, id=key, **info.model_dump()))
                emit(c, tenant, "pet.created", key)
            for j, r in enumerate(p["records"]):
                e = Entry(kind=r["type"], note=r["note"], due=r["date"], cents=cents(r["cost"]))
                done = r["done"]
                if type(done) is not bool:
                    raise ValueError("Ambiguous status")
                claim = e.kind == "Claim follow-up"
                counts["records"] += 1
                counts["claims" if claim else "spent" if done else "planned"] += e.cents
                eid = str(uuid5(NAMESPACE_URL, f"{key}/{j}"))
                fingerprint = hashstr(json.dumps(r, sort_keys=True, default=str))
                counts["duplicates"] += int(fingerprint in seen)
                seen.add(fingerprint)
                pet_report["rows"].append({"ordinal": j, "id": eid, "digest": fingerprint})
                pet_report["categories"][e.kind] = pet_report["categories"].get(e.kind, 0) + 1
                pet_report["claims" if claim else "spent" if done else "planned"] += e.cents
                if apply:
                    c.execute(
                        events.insert().values(
                            tenant=tenant,
                            id=eid,
                            pet=key,
                            **e.model_dump(),
                            done=done,
                            version=1,
                            request_key=f"import:{key}:{j}",
                            fingerprint=digest,
                        )
                    )
                    if done and e.cents and not claim:
                        c.execute(ledger.insert().values(tenant=tenant, id=eid, cents=e.cents))
                    emit(c, tenant, "event.imported", eid)
        if apply:
            c.execute(imports.insert().values(tenant=tenant, id=digest, report=counts))
    return {**counts, "status": "imported" if apply else "dry run"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["seed", "migrate", "import"])
    parser.add_argument("--file", type=Path)
    parser.add_argument("--tenant", choices=["A", "B"])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    db = connect()
    if db.url.host not in (None, "127.0.0.1", "localhost"):
        raise SystemExit("Local databases only")
    if args.command == "migrate":
        migrate(db)
    if args.command == "seed":
        root = Path(".local")
        root.mkdir(mode=0o700, exist_ok=True)
        os.umask(0o077)
        secret = root / "seed"
        if not secret.exists():
            secret.write_text(secrets.token_hex(32))
        keys = seed(db, secret.read_text())
        (root / "accounts.json").write_text(json.dumps(keys, indent=2))
        print("Local fixture sign-in keys saved to .local/accounts.json")
    if args.command == "import":
        if not args.file or not args.tenant:
            parser.error("Provide --file and --tenant")
        print(
            import_snapshot(
                db, args.tenant, json.loads(args.file.read_text(), parse_float=Decimal), args.apply
            )
        )
