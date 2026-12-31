"""Bounded development replay. No credentials or dependency on the API runtime."""

import hashlib
import json
from collections import defaultdict
from datetime import date, datetime


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def envelope(event):
    return canonical({"count": 1, "sha256": digest(event), "event": event})


def read_batch(path):
    packet = json.loads(path.read_text())
    if (
        not isinstance(packet, dict)
        or packet.get("count") != 1
        or packet.get("sha256") != digest(packet.get("event"))
    ):
        raise ValueError("Invalid landing manifest")
    return packet["event"]


def valid(e):
    if type(e) != dict or set(e) != {
        "id",
        "tenant",
        "kind",
        "at",
        "aggregate_id",
        "version",
        "animal_id",
        "schema_version",
        "payload",
    }:
        return False
    if any(
        not isinstance(e[k], str) or not e[k]
        for k in ("id", "tenant", "kind", "at", "aggregate_id", "animal_id")
    ):
        return False
    if (
        type(e["version"]) != int
        or e["version"] < 1
        or type(e["schema_version"]) != int
        or e["schema_version"] != 1
    ):
        return False
    try:
        if datetime.fromisoformat(e["at"]).tzinfo is None:
            return False
        p = e["payload"]
        if type(p) != dict:
            return False
        if e["kind"] == "pet.deleted":
            return e["animal_id"] == e["aggregate_id"] and p == {}
        if e["kind"] in ("pet.created", "pet.updated"):
            return (
                e["animal_id"] == e["aggregate_id"]
                and set(p) == {"species", "age", "cap"}
                and isinstance(p["species"], str)
                and type(p["age"]) == int
                and 0 <= p["age"] <= 150
                and type(p["cap"]) == int
                and 0 <= p["cap"] <= 100000000
            )
        return (
            e["kind"] in ("event.created", "event.updated", "event.imported", "event.completed")
            and set(p) == {"due", "cents", "kind", "done"}
            and date.fromisoformat(p["due"]).isoformat() == p["due"]
            and type(p["cents"]) == int
            and 0 <= p["cents"] <= 100000000
            and type(p["done"]) == bool
            and isinstance(p["kind"], str)
            and bool(p["kind"])
        )
    except (ValueError, TypeError):
        return False


def project(rows):
    """Full refresh for small synthetic batches. Suppress incomplete animal histories."""
    if len(rows) > 10000:
        raise ValueError("Use bounded synthetic batches")
    quality = {
        "arrivals": len(rows),
        "accepted": 0,
        "duplicates": 0,
        "quarantined": 0,
        "pending": 0,
    }
    blocked = set()
    ids = defaultdict(set)
    versions = defaultdict(set)
    inputs = []
    for e in rows:
        if not valid(e):
            quality["quarantined"] += 1
            continue
        key = (e["tenant"], e["kind"].split(".")[0], e["aggregate_id"])
        identity = (key[0], e["id"])
        v = (*key, e["version"])
        ids[identity].add(digest(e))
        versions[v].add(digest(e))
        inputs.append((e, key, identity, v))
    groups = defaultdict(dict)
    for e, key, identity, v in inputs:
        animal = (key[0], e["animal_id"])
        if len(ids[identity]) > 1 or len(versions[v]) > 1:
            blocked.add(animal)
            quality["quarantined"] += 1
        elif e["version"] in groups[key]:
            quality["duplicates"] += 1
        else:
            groups[key][e["version"]] = e
    current = {}
    history = []
    for key, seq in sorted(groups.items()):
        animals = {(key[0], e["animal_id"]) for e in seq.values()}
        if len(animals) != 1 or max(seq) != len(seq):
            blocked.update(animals)
            quality["pending"] += len(seq)
            continue
        quality["accepted"] += len(seq)
        history.extend(seq[i] for i in sorted(seq))
        if any(e["kind"] == "pet.deleted" for e in seq.values()):
            blocked.update(animals)
        current[key] = seq[len(seq)]
    pets = {
        (t, k): {"tenant": t, "animal_id": k, "version": e["version"], **e["payload"]}
        for (t, kind, k), e in current.items()
        if kind == "pet" and (t, k) not in blocked
    }
    totals = defaultdict(lambda: {"spent": 0, "planned": 0})
    calendar = []
    for (t, kind, k), e in current.items():
        if kind != "event" or (t, e["animal_id"]) not in pets:
            continue
        p = e["payload"]
        calendar.append(
            {"tenant": t, "animal_id": e["animal_id"], "id": k, "version": e["version"], **p}
        )
        if p["kind"] != "Claim follow-up":
            totals[t, p["due"][:7]]["spent" if p["done"] else "planned"] += p["cents"]
    if quality["arrivals"] != sum(v for k, v in quality.items() if k != "arrivals"):
        raise ValueError("Conservation failed")
    # Any unresolved row could affect an entire household's budget.
    safe = not (quality["quarantined"] or quality["pending"])

    def raw(events):
        return [{"body": canonical(e), "sha256": digest(e)} for e in events]

    return {
        "bronze.events_raw": raw(rows),
        "silver.history": raw(history),
        "ops.quality": [quality],
        "gold.animal_360": list(pets.values()) if safe else [],
        "gold.care_calendar": calendar if safe else [],
        "gold.household_monthly_cost": [
            {"tenant": t, "month": m, **amount} for (t, m), amount in sorted(totals.items())
        ]
        if safe
        else [],
    }


SCHEMAS = {
    "bronze.events_raw": dict.fromkeys(["body", "sha256"], "STRING"),
    "silver.history": dict.fromkeys(["body", "sha256"], "STRING"),
    "ops.quality": dict.fromkeys(
        ["accepted", "pending", "quarantined", "duplicates", "arrivals"], "BIGINT"
    ),
    "gold.animal_360": {
        "tenant": "STRING",
        "animal_id": "STRING",
        "version": "BIGINT",
        "age": "BIGINT",
        "species": "STRING",
        "cap": "BIGINT",
    },
    "gold.household_monthly_cost": {
        "tenant": "STRING",
        "month": "STRING",
        "spent": "BIGINT",
        "planned": "BIGINT",
    },
    "gold.care_calendar": {
        "tenant": "STRING",
        "animal_id": "STRING",
        "id": "STRING",
        "version": "BIGINT",
        "kind": "STRING",
        "due": "STRING",
        "cents": "BIGINT",
        "done": "BOOLEAN",
    },
}
