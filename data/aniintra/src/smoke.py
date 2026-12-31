# Databricks notebook source
"""Dev-only serverless job. Writes only synthetic_* tables in aniintra_dev."""

from pathlib import Path
from uuid import uuid4

from pipeline import SCHEMAS, envelope, project, read_batch
from scenarios import fixtures, verify

# COMMAND ----------
verify(project)
landing = Path("/Volumes/aniintra_dev/bronze/landing/synthetic") / uuid4().hex
landing.mkdir(parents=True)
for i, row in enumerate(fixtures()[0]):
    (landing / f"{i}.json").write_text(envelope(row))
events = [read_batch(p) for p in sorted(landing.glob("*.json"))]
assert events == fixtures()[0]
for batch in (events, events[::-1]):
    for key, rows in project(batch).items():
        layer, table = key.split(".")
        ddl = ", ".join(f"`{k}` {v}" for k, v in SCHEMAS[key].items())
        dest = f"aniintra_dev.{layer}.synthetic_{table}"
        frame = spark.createDataFrame(rows, schema=ddl)  # noqa: F821
        frame.write.format("delta").mode("overwrite").saveAsTable(dest)
        saved = spark.table(dest).collect()  # noqa: F821
        assert sorted([r.asDict() for r in saved], key=str) == sorted(
            rows, key=lambda r: str({k: r[k] for k in SCHEMAS[key]})
        )
