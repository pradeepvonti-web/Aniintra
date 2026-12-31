import json

from deltalake import DeltaTable
from fastapi.testclient import TestClient

from data.aniintra.src.local import publish
from data.aniintra.src.pipeline import project, read_batch
from data.aniintra.src.relay import relay
from services.api.main import create_app, seed
from services.api.store import connect


def test_lake(tmp_path):
    db = connect("sqlite:///" + str(tmp_path / "a.db"))
    keys = seed(db, "fixture")
    c = TestClient(create_app(db), headers={"Authorization": "Bearer " + keys["A"]})
    url = "/v1/pets/max-A/events"
    item = {"kind": "Food refill", "cents": 4800, "due": "2027-01-08", "note": "PRIVATE"}
    eid = c.post(url, json=item, headers={"Idempotency-Key": "a"}).json()["id"]
    assert c.post(url + "/" + eid + "/complete", json={"version": 1}).is_success
    landing = tmp_path / "landing"
    assert relay(db, "A", landing) == 3
    assert relay(db, "A", landing) == 0
    assert relay(db, "B", landing) == 1
    files = list(landing.glob("*.json"))
    assert len(files) == 4
    lines = [read_batch(f) for f in files]
    assert "PRIVATE" not in str(lines)
    result = project(lines + lines)
    assert result["ops.quality"][0]["duplicates"] == 4
    assert len(result["gold.animal_360"]) == 2
    assert result["gold.household_monthly_cost"] == [
        {"tenant": "A", "month": "2027-01", "spent": 4800, "planned": 0}
    ]
    for _ in range(2):
        publish(tmp_path / "delta", result)
    table = DeltaTable(str(tmp_path / "delta" / "gold.household_monthly_cost"))
    assert (
        table.to_pyarrow_table(engine="datafusion").to_pylist()
        == result["gold.household_monthly_cost"]
    )
    assert table.version() == 1
    files[0].write_text(json.dumps({"event": {}}))
    import pytest

    with pytest.raises(ValueError):
        read_batch(files[0])


def test_replay():
    from data.aniintra.src.scenarios import verify

    verify(project)


def test_infra():
    from pathlib import Path

    import hcl2
    import yaml

    config = yaml.safe_load(Path("data/aniintra/databricks.yml").read_text())
    assert set(config["targets"]) == {"dev", "free"}
    task = config["targets"]["free"]["resources"]["jobs"]["free_lab"]["tasks"][0]
    assert set(task) == {"task_key", "notebook_task"}
    assert task["notebook_task"]["notebook_path"] == "./FreeEdition.ipynb"
    job = config["targets"]["dev"]["resources"]["jobs"]["synthetic_smoke"]
    script = Path("data/aniintra") / job["tasks"][0]["notebook_task"]["notebook_path"]
    compile(script.read_text(), str(script), "exec")
    assert hcl2.loads(Path("infra/dev/main.tf").read_text())["resource"]


def test_free():
    from pathlib import Path

    from scripts.free_notebook import notebook

    saved = json.loads(Path("data/aniintra/FreeEdition.ipynb").read_text())
    assert saved == notebook()
    namespace = {}
    for cell in saved["cells"]:
        if cell["cell_type"] == "code":
            code = compile("".join(cell["source"]), "free", "exec")
            if cell["id"] != "managed":
                exec(code, namespace)  # noqa: S102 - checked against trusted local generator
    assert namespace["products"]["ops.quality"][0]["duplicates"] == 1
