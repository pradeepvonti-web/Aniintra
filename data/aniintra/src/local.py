import pyarrow as pa
from deltalake import write_deltalake

from .pipeline import SCHEMAS


def publish(root, products):
    for name, rows in products.items():
        types = {"STRING": pa.string(), "BIGINT": pa.int64(), "BOOLEAN": pa.bool_()}
        schema = pa.schema([(k, types[t]) for k, t in SCHEMAS[name].items()])
        write_deltalake(
            str(root / name), pa.Table.from_pylist(rows, schema=schema), mode="overwrite"
        )


if __name__ == "__main__":
    import json
    import secrets
    from pathlib import Path
    from tempfile import mkdtemp

    from services.api.main import seed
    from services.api.store import connect
    from services.api.tools import import_snapshot

    from .pipeline import project, read_batch
    from .relay import relay

    base = Path(".local")
    base.mkdir(exist_ok=True)
    root = Path(mkdtemp(dir=base, prefix="lake-"))
    db = connect("sqlite:///" + str(root / "synthetic.db"))
    seed(db, secrets.token_hex())
    import_snapshot(db, "A", json.loads(Path("tests/fixture.json").read_text()), True)
    for tenant in ("A", "B"):
        relay(db, tenant, root / "landing")
    products = project([read_batch(file) for file in sorted((root / "landing").glob("*.json"))])
    publish(root / "delta", products)
    print(root, products["ops.quality"], products["gold.household_monthly_cost"])
