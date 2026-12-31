"""One immutable, checksummed file per committed event. Single local writer."""

import os
from datetime import UTC, datetime

from sqlalchemy import select

from services.api.store import outbox, receipts, scope

from .pipeline import digest, envelope, read_batch, valid


def relay(db, tenant, root):
    root.mkdir(parents=True, exist_ok=True)
    count = 0
    with db.begin() as c:
        scope(c, tenant)
        sent = select(receipts.c.id).where(receipts.c.tenant == tenant)
        for r in c.execute(
            select(outbox).where(outbox.c.tenant == tenant, ~outbox.c.id.in_(sent))
        ).mappings():
            e = {"id": r.id, "tenant": tenant, "kind": r.kind, "at": r.created_at, **r.body}
            if not valid(e):
                raise ValueError(
                    "Unsupported reference-only or invalid event. Rehearse on a fresh database."
                )
            path = root / (digest([tenant, r.id]) + ".json")
            if not path.exists():
                tmp = path.with_suffix(".part")
                with tmp.open("w") as f:
                    f.write(envelope(e))
                    f.flush()
                    os.fsync(f.fileno())
                tmp.replace(path)
                fd = os.open(root, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            if read_batch(path) != e:
                raise ValueError("Landing conflict")
            c.execute(
                receipts.insert().values(
                    tenant=tenant,
                    id=r.id,
                    path=path.name,
                    digest=digest(e),
                    at=datetime.now(UTC).isoformat(),
                )
            )
            count += 1
    return count
