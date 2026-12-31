"""Synthetic contract exercised by both the local suite and Databricks."""


def fixtures():
    pet = {
        "id": "a",
        "tenant": "A",
        "kind": "pet.created",
        "aggregate_id": "max",
        "animal_id": "max",
        "schema_version": 1,
        "version": 1,
        "at": "2027-01-08T12:00:00Z",
        "payload": {"species": "Dog", "age": 7, "cap": 27500},
    }
    task = {
        **pet,
        "id": "food",
        "kind": "event.created",
        "aggregate_id": "refill",
        "payload": {"due": "2027-01-31", "cents": 4800, "kind": "Food refill", "done": False},
    }
    delivered = {
        **task,
        "kind": "event.completed",
        "id": "received",
        "version": 2,
        "payload": {**task["payload"], "done": True},
    }
    moved = {
        **task,
        "kind": "event.updated",
        "id": "moved",
        "version": 2,
        "payload": {**task["payload"], "due": "2027-02-01"},
    }
    return [pet, {**pet, "tenant": "B"}, delivered, task, delivered], moved


def verify(project):
    events, moved = fixtures()
    result = project(events)
    assert result["gold.household_monthly_cost"] == [
        {"tenant": "A", "month": "2027-01", "spent": 4800, "planned": 0}
    ]
    assert len(result["gold.animal_360"]) == 2
    assert result["ops.quality"][0]["duplicates"] == 1
    assert project(events[::-1])["gold.care_calendar"] == result["gold.care_calendar"]
    assert project([events[0], moved, events[3]])["gold.household_monthly_cost"] == [
        {"tenant": "A", "month": "2027-02", "spent": 0, "planned": 4800}
    ]
    assert project([events[0], events[2]])["ops.quality"][0]["pending"] == 1
    assert project([*events, moved])["ops.quality"][0]["quarantined"] == 3
    assert project([*events, {}])["gold.animal_360"] == []
    tombstone = {**events[0], "id": "deleted", "kind": "pet.deleted", "version": 2, "payload": {}}
    removed = project([tombstone, *events])
    assert [r["tenant"] for r in removed["gold.animal_360"]] == ["B"]
    assert not removed["gold.care_calendar"]
