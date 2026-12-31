"""Export the shared M2 transformations as one dependency-free notebook."""

import json
from pathlib import Path

ROOT = Path("data/aniintra")


def notebook():
    cells = []

    def add(name, source, kind="code"):
        fields = {"outputs": [], "execution_count": None} if kind == "code" else {}
        cells.append(
            {
                "id": name,
                "cell_type": kind,
                "metadata": {},
                "source": source.rstrip().splitlines(True),
                **fields,
            }
        )

    add(
        "intro",
        """# Aniintra · Free Edition serverless lab
For personal learning with fictional data only. Use the default writable workspace catalog.
Run all cells to verify duplicate delivery, corrections and deletion, then save six managed Delta tables in a new isolated schema. No external storage or packages are needed.
Each run creates a separate schema. Remove only that run's schema after inspection.""",
        "markdown",
    )
    for name in ("pipeline", "scenarios"):
        add(name, (ROOT / "src" / (name + ".py")).read_text())
    add(
        "check",
        """verify(project)
products = project(fixtures()[0])
print(products["ops.quality"], products["gold.household_monthly_cost"])""",
    )
    add(
        "managed",
        """from uuid import uuid4

spark = globals()["spark"]
catalog = spark.sql("SELECT current_catalog()").first()[0]
if catalog.lower() in {"system", "samples", "hive_metastore"}:
    raise ValueError("Select your own writable Free Edition catalog")
schema = "aniintra_lab_" + uuid4().hex[:12]
spark.sql(f"CREATE SCHEMA `{schema}`")
print("Lab schema", catalog, schema)
for key, rows in products.items():
    name = schema + "." + key.replace(".", "_")
    ddl = ", ".join(f"`{k}` {v}" for k, v in SCHEMAS[key].items())
    frame = spark.createDataFrame(rows, schema=ddl)
    frame.write.format("delta").mode("errorifexists").saveAsTable(name)
    actual = [canonical(row.asDict()) for row in spark.table(name).collect()]
    assert sorted(actual) == sorted(map(canonical, rows)), name
    print(name, len(actual))
display(spark.table(schema + ".gold_household_monthly_cost"))""",
    )
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"name": "python3", "language": "python", "display_name": "Python 3"}
        },
        "cells": cells,
    }


if __name__ == "__main__":
    (ROOT / "FreeEdition.ipynb").write_text(
        json.dumps(notebook(), indent=1, ensure_ascii=False) + "\n"
    )
