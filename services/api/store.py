"""Local M1 storage. Clinical integrations and production identity are disabled."""

import os

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    create_engine,
    event,
    text,
)
from sqlalchemy import Column as C

schema = MetaData()


def entity(name, *cols):
    return Table(
        name,
        schema,
        C("tenant", String, primary_key=True),
        C("id", String, primary_key=True),
        *cols,
    )


def required(name, t=String):
    return C(name, t, nullable=False)


def pet_fk():
    return ForeignKeyConstraint(["tenant", "pet"], ["pets.tenant", "pets.id"])


accounts = Table(
    "accounts",
    schema,
    C("digest", String, primary_key=True),
    required("tenant"),
    required("role"),
    C("pet", String),
    C("invite", String),
    C("expires", Integer),
)
sessions = Table(
    "sessions",
    schema,
    C("digest", String, primary_key=True),
    required("account"),
    required("expires", Integer),
)
pets = entity(
    "pets",
    required("name"),
    required("breed"),
    required("species"),
    required("age", Integer),
    required("cap", Integer),
    C("version", Integer, nullable=False, server_default="1"),
)
events = entity(
    "events",
    required("pet"),
    required("kind"),
    required("due", Date),
    required("note"),
    required("cents", Integer),
    required("version", Integer),
    required("done", Boolean),
    required("request_key"),
    required("fingerprint"),
    pet_fk(),
    UniqueConstraint("tenant", "request_key"),
)
ledger = entity(
    "ledger",
    required("cents", Integer),
    ForeignKeyConstraint(["tenant", "id"], ["events.tenant", "events.id"]),
)
outbox = entity("outbox", required("kind"), required("body", JSON), required("created_at"))
imports = entity("imports", required("report", JSON))


invitations = entity(
    "invitations",
    required("pet"),
    required("account"),
    required("expires", Integer),
    required("state"),
    pet_fk(),
)
audit = entity(
    "access_log", required("actor"), required("route"), required("status", Integer), required("at")
)
history = entity(
    "revisions_log", required("item"), required("actor"), required("before", JSON), required("at")
)
receipts = entity("relay_receipts", required("digest"), required("path"), required("at"))


def connect(url=None):
    if os.getenv("APP_ENV", "local") not in ("local", "test"):
        raise RuntimeError("Fixture authentication is forbidden outside local/test")
    db = create_engine(url or os.getenv("DATABASE_URL") or "sqlite:///aniintra.db")
    if db.dialect.name == "sqlite":

        @event.listens_for(db, "connect")
        def configure(con, _):
            con.execute("PRAGMA foreign_keys=ON")

    return db


def scope(con, tenant):
    if con.dialect.name == "postgresql":
        con.execute(text("SELECT set_config('ani.tenant', :t, true)"), {"t": tenant})


def migrate(db):
    with db.begin() as con:
        con.execute(text("CREATE TABLE IF NOT EXISTS revisions (version INTEGER PRIMARY KEY)"))
        current = con.scalar(text("SELECT max(version) FROM revisions"))
        if current == 2:
            return
        if current not in (1, None):
            raise RuntimeError("Unknown database revision")
        schema.create_all(con)
        if current == 1:
            con.execute(text("ALTER TABLE pets ADD COLUMN version INTEGER NOT NULL DEFAULT 1"))
            con.execute(text("ALTER TABLE accounts ADD COLUMN invite VARCHAR"))
            con.execute(text("ALTER TABLE accounts ADD COLUMN expires INTEGER"))
        # Limit all existing unbounded fixture sitter credentials on upgrade.
        con.execute(text("UPDATE accounts SET expires=0 WHERE role='sitter' AND expires IS NULL"))
        tables = [invitations, audit, history, receipts]
        if not current:
            tables.extend([pets, events, ledger, outbox, imports])
            con.execute(text("INSERT INTO revisions VALUES(1)"))
        if db.dialect.name == "postgresql":
            for t in tables:
                con.execute(text(f"ALTER TABLE {t.name} ENABLE ROW LEVEL SECURITY"))
                con.execute(text(f"ALTER TABLE {t.name} FORCE ROW LEVEL SECURITY"))
                con.execute(
                    text(
                        f"CREATE POLICY isolate ON {t.name} USING (tenant=current_setting('ani.tenant',true)) WITH CHECK (tenant=current_setting('ani.tenant',true))"
                    )
                )
        con.execute(text("INSERT INTO revisions VALUES(2)"))
