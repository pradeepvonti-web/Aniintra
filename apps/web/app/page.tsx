"use client";
import { useState, useEffect, FormEvent } from "react";
type Pet = {
  name: string;
  id: string;
  species: string;
  age: number;
  breed: string;
  cap: number;
  version: number;
};
type Entry = {
  id?: string;
  kind: string;
  note?: string;
  due: string;
  cents?: number;
  done?: boolean;
  version?: number;
};
type Summary = {
  tasks: Entry[];
  cap?: number;
  spent: number;
  planned: number;
  date: string;
  through: string;
};
const money = (n: number) =>
  (n / 100).toLocaleString("en-US", { currency: "USD", style: "currency" });
const kinds = [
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
];
const cents = (v: FormDataEntryValue | null) => Math.round(Number(v) * 100);
export default function Home() {
  const [token, setToken] = useState(""),
    [pets, setPets] = useState<Pet[]>([]),
    [id, setId] = useState(""),
    [summary, setSummary] = useState<Summary>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState(false),
    [entry, setEntry] = useState<Entry>(),
    [revision, setRevision] = useState<number>(),
    [account, setAccount] = useState(""),
    [grants, setGrants] = useState<
      { pet: string; id: string; state: string; expires: number }[]
    >([]),
    [issued, setIssued] = useState(""),
    [share, setShare] = useState(false);
  const pet = pets.find((p) => p.id === id);
  async function request(
    path: string,
    key: string,
    body?: object,
    nonce?: string,
    method?: string,
  ) {
    const res = await fetch("/v1" + path, {
      cache: "no-store",
      method: method || (body ? "POST" : "GET"),
      headers: {
        Authorization: "Bearer " + key,
        "Content-Type": "application/json",
        ...(nonce ? { "Idempotency-Key": nonce } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (res.status === 401 && token) {
      sessionStorage.removeItem("ani-key");
      sessionStorage.removeItem("ani-pet");
      location.reload();
      throw Error("Session expired");
    }
    if (res.status === 409 && method === "PATCH") {
      const { detail } = await res.json();
      if (typeof detail === "object") {
        setRevision(detail.version);
        throw Error(
          "Your draft is still below. Review the latest saved values before resubmitting. " +
            Object.entries(detail)
              .map(
                ([k, v]) =>
                  k +
                  " = " +
                  (k === "cents" || k === "cap" ? money(Number(v)) : v),
              )
              .join(" · "),
        );
      }
      throw Error(detail);
    }
    if (!res.ok)
      throw Error(
        (
          {
            401: "Check the local sign-in key.",
            403: "This account cannot perform that action.",
            409: "Record changed. Refresh before trying again.",
            422: "Check the required fields and amounts.",
          } as Record<number, string>
        )[res.status] || "Could not connect. Retry once the API is available.",
      );
    return res.json();
  }
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }
  async function signIn(key: string) {
    const session = await request("/sessions", key, {});
    if (token)
      await request("/sessions", token, undefined, undefined, "DELETE");
    await load(session.key);
    setIssued("");
  }
  async function load(key: string, preferred?: string) {
    const list: Pet[] = await request("/pets", key);
    const pid = list.find((p) => p.id === preferred)?.id || list[0]?.id;
    const today = pid
      ? await request("/pets/" + pid + "/today", key)
      : undefined;
    const me = await request("/me", key);
    setAccount(me.account);
    setGrants(me.role === "owner" ? await request("/invites", key) : []);
    setShare(false);
    setEditing(false);
    setEntry(undefined);
    setRevision(undefined);
    setToken(key);
    setPets(list);
    setId(pid);
    setSummary(today);
    setAdding(!pid);
    sessionStorage.setItem("ani-key", key);
    sessionStorage.setItem("ani-pet", pid || "");
  }
  useEffect(() => {
    const key = sessionStorage.getItem("ani-key");
    if (key)
      void run(() => load(key, sessionStorage.getItem("ani-pet") || undefined));
  }, []);
  useEffect(() => {
    if (!token || summary?.cap !== undefined) return;
    const refresh = () => {
      void request("/me", token).catch(() => {});
    };
    const timer = setInterval(refresh, 15000);
    window.addEventListener("focus", refresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [token, summary]);
  function submit(e: FormEvent<HTMLFormElement>, mode: string) {
    e.preventDefault();
    const f = e.currentTarget,
      d = new FormData(f);
    void run(async () => {
      if (mode === "login") return signIn(String(d.get("key")).trim());
      if (mode === "pet") {
        const result = await request(
          editing ? "/pets/" + id : "/pets",
          token,
          {
            ...(editing ? { version: revision ?? pet?.version } : {}),
            name: d.get("name"),
            species: d.get("species"),
            breed: d.get("breed") || "Unknown",
            age: Number(d.get("age")),
            cap: cents(d.get("limit")),
          },
          undefined,
          editing ? "PATCH" : "POST",
        );
        await load(token, result.id);
        return;
      }
      if (mode === "grant") {
        await request("/invites", token, {
          account: d.get("account"),
          hours: Number(d.get("hours")),
          pet: id,
        });
        await load(token, id);
        setShare(true);
        return;
      }
      if (mode === "accept") {
        const result = await request(
          "/invites/" +
            encodeURIComponent(String(d.get("code")).trim()) +
            "/accept",
          token,
          {},
        );
        setIssued(result.key);
        return;
      }
      const payload = {
        kind: d.get("kind") ?? entry?.kind,
        note: d.get("note"),
        due: d.get("due"),
        cents: cents(d.get("cost")),
      };
      if (entry) {
        await request(
          "/pets/" + id + "/events/" + entry.id,
          token,
          { ...payload, version: revision ?? entry.version },
          undefined,
          "PATCH",
        );
        await load(token, id);
        return;
      }
      const fingerprint = JSON.stringify(payload);
      if (f.dataset.payload !== fingerprint) {
        f.dataset.payload = fingerprint;
        f.dataset.key = crypto.randomUUID();
      }
      await request("/pets/" + id + "/events", token, payload, f.dataset.key);
      f.reset();
      delete f.dataset.payload;
      await load(token, id);
    });
  }
  const owner = summary?.cap !== undefined || !pets.length;
  const total = summary ? summary.spent + summary.planned : 0;
  return (
    <>
      <header>
        <strong>
          an<span>ii</span>ntra
        </strong>
        <small>LOCAL PILOT &nbsp; / &nbsp; SYNTHETIC DATA</small>
        {token && (
          <button
            disabled={busy}
            onClick={async () => {
              try {
                await request(
                  "/sessions",
                  token,
                  undefined,
                  undefined,
                  "DELETE",
                );
              } finally {
                sessionStorage.removeItem("ani-key");
                sessionStorage.removeItem("ani-pet");
                location.reload();
              }
            }}
          >
            Sign out
          </button>
        )}
      </header>
      {issued && (
        <article role="status">
          Save this local {token ? "sitter" : "owner"} key now. It is shown only
          here.
          <p>
            <code>{issued}</code>
          </p>
          <button
            disabled={busy}
            onClick={() =>
              void run(async () => {
                await signIn(issued);
                setIssued("");
              })
            }
          >
            Open workspace
          </button>
        </article>
      )}
      {error && <p role="alert">{error}</p>}
      {busy && <div role="status">Updating…</div>}
      {!token ? (
        <section>
          <div>
            <small>FAMILY CARE</small>
            <h1>
              Every animal
              <br />
              has a story<span>.</span>
            </h1>
            <p>Keep daily routines, appointments and spending together.</p>
          </div>
          <form onSubmit={(e) => submit(e, "login")}>
            <h2>Open your workspace</h2>
            <label>
              Local sign-in key
              <input required name="key" type="password" autoComplete="off" />
            </label>
            <button disabled={busy}>Sign in →</button>
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() =>
                void run(async () =>
                  setIssued((await request("/households", "", {})).key),
                )
              }
            >
              Create local household
            </button>
            <p>
              Use the key created by make seed-demo. For local evaluation only.
            </p>
          </form>
        </section>
      ) : (
        <>
          <nav>
            <select
              aria-label="Select pet"
              disabled={busy}
              value={id || ""}
              onChange={(e) => void run(() => load(token, e.target.value))}
            >
              {pets.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {p.breed}
                </option>
              ))}
            </select>
            {owner && (
              <button
                disabled={busy}
                onClick={() => {
                  setAdding(!adding);
                  setEditing(false);
                  setEntry(undefined);
                  setRevision(undefined);
                  setError("");
                }}
              >
                {adding ? "Close" : "+ Add pet"}
              </button>
            )}
            {pet && owner && (
              <button
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    const data = await request(
                      "/pets/" + id + "/export",
                      token,
                    );
                    const a = document.createElement("a");
                    a.href = URL.createObjectURL(
                      new Blob([JSON.stringify(data, null, 2)], {
                        type: "application/json",
                      }),
                    );
                    a.download = "aniintra.json";
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
                  })
                }
              >
                Export JSON
              </button>
            )}
            {pet && owner && !adding && (
              <button
                disabled={busy}
                onClick={() => {
                  setAdding(true);
                  setEditing(true);
                  setEntry(undefined);
                  setRevision(undefined);
                  setError("");
                }}
              >
                Edit profile
              </button>
            )}
            {owner && (
              <button
                disabled={busy}
                aria-expanded={share}
                onClick={() => setShare(!share)}
              >
                Household access
              </button>
            )}
          </nav>
          {share && owner && (
            <main>
              <form onSubmit={(e) => submit(e, "accept")}>
                <h2>Join as a sitter</h2>
                <p>
                  Give the owner your account ID below. Keep your sign-in key
                  private.
                </p>
                <p>
                  <code>{account}</code>
                </p>
                <label>
                  Invitation code
                  <input required name="code" />
                </label>
                <button disabled={busy}>Accept invitation</button>
              </form>
              {pet && (
                <form onSubmit={(e) => submit(e, "grant")}>
                  <h2>Share {pet.name}’s checklist</h2>
                  <p>
                    Food and activity only. Share the invitation code directly
                    with your sitter.
                  </p>
                  <label>
                    Sitter account ID
                    <input required pattern="[a-f0-9]{64}" name="account" />
                  </label>
                  <label>
                    Hours of access
                    <input
                      type="number"
                      name="hours"
                      required
                      min="1"
                      max="168"
                      defaultValue="24"
                    />
                  </label>
                  <button disabled={busy}>Create invitation</button>
                  {grants
                    .filter((g) => g.pet === id)
                    .map((g) => (
                      <div className="entry" key={g.id}>
                        <p>
                          {g.state} · expires{" "}
                          {new Date(g.expires * 1000).toLocaleString()}
                        </p>
                        <p>
                          <code>{g.id}</code>
                        </p>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void run(async () => {
                              await request(
                                "/invites/" + g.id,
                                token,
                                undefined,
                                undefined,
                                "DELETE",
                              );
                              await load(token, id);
                              setShare(true);
                            })
                          }
                        >
                          Revoke access
                        </button>
                      </div>
                    ))}
                </form>
              )}
            </main>
          )}
          {adding && (
            <form onSubmit={(e) => submit(e, "pet")}>
              <h2>Pet profile</h2>
              <label>
                Name
                <input
                  name="name"
                  defaultValue={editing ? pet?.name : undefined}
                  required
                  maxLength={60}
                />
              </label>
              <label>
                Species
                <input
                  name="species"
                  defaultValue={editing ? pet?.species : undefined}
                  required
                  maxLength={30}
                />
              </label>
              <label>
                Breed
                <input
                  name="breed"
                  defaultValue={editing ? pet?.breed : undefined}
                  maxLength={80}
                />
              </label>
              <label>
                Age in years
                <input
                  name="age"
                  defaultValue={editing ? pet?.age : undefined}
                  type="number"
                  min="0"
                  max="150"
                  required
                />
              </label>
              <label>
                Monthly cap ($, optional)
                <input
                  name="limit"
                  defaultValue={editing ? pet && pet.cap / 100 : undefined}
                  type="number"
                  min="0"
                  step=".01"
                />
              </label>
              <button disabled={busy}>
                {revision ? "Resubmit profile" : "Save pet"}
              </button>
            </form>
          )}
          {summary && pet && !adding && (
            <>
              <section>
                <div>
                  <small>
                    {pet.species} / {pet.age} YEARS
                  </small>
                  <h1>{pet.name}’s day</h1>
                  <p>
                    {owner
                      ? "Care calendar and monthly spending"
                      : "Sitter checklist · Read only"}
                  </p>
                </div>
                {owner && (
                  <div>
                    <small>THIS MONTH</small>
                    <h2>{money(total)}</h2>
                    <p>
                      {money(summary.spent)} spent · {money(summary.planned)}{" "}
                      planned
                    </p>
                    <b>
                      {summary.cap
                        ? money(Math.abs(summary.cap - total)) +
                          (total > summary.cap ? " over limit" : " available")
                        : "No cap set"}
                    </b>
                  </div>
                )}
              </section>
              <main>
                <article>
                  <h2>Care calendar</h2>
                  {!summary.tasks.length && <p>No care tasks yet.</p>}
                  {summary.tasks.map((e, j) => (
                    <div className="entry" key={e.id || j}>
                      <small>
                        {e.done
                          ? "DONE"
                          : !owner
                            ? "PLANNED"
                            : e.due < summary.date
                              ? "OVERDUE"
                              : e.due <= summary.through
                                ? "NEXT 7 DAYS"
                                : "LATER"}{" "}
                        · {e.due}
                      </small>
                      <h3>
                        {e.kind} {owner && money(e.cents!)}
                      </h3>
                      <p>{e.note}</p>
                      {owner && (
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => {
                            setEntry(e);
                            setRevision(undefined);
                            setError("");
                            document.getElementById("editor")?.scrollIntoView();
                          }}
                        >
                          {e.done ? "Edit note" : "Edit task"}
                        </button>
                      )}
                      {owner && !e.done && !entry && (
                        <button
                          disabled={busy}
                          onClick={() =>
                            void run(async () => {
                              await request(
                                "/pets/" + id + "/events/" + e.id + "/complete",
                                token,
                                { version: e.version },
                              );
                              await load(token, id);
                            })
                          }
                        >
                          {e.kind === "Food refill"
                            ? "Mark delivered"
                            : "Mark done"}
                        </button>
                      )}
                    </div>
                  ))}
                </article>
                {owner && (
                  <form
                    id="editor"
                    key={entry?.id || id}
                    onSubmit={(e) => submit(e, "event")}
                  >
                    <h2>{entry ? "Edit record" : "New care task"}</h2>
                    <label>
                      Category
                      <select
                        name="kind"
                        defaultValue={entry?.kind}
                        disabled={entry?.done}
                      >
                        {kinds.map((k) => (
                          <option key={k}>{k}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Due date
                      <input
                        name="due"
                        defaultValue={entry?.due ?? summary.date}
                        readOnly={entry?.done}
                        required
                        type="date"
                      />
                    </label>
                    <label>
                      Note
                      <input
                        name="note"
                        defaultValue={entry?.note}
                        required
                        maxLength={500}
                      />
                    </label>
                    <label>
                      Amount ($)
                      <input
                        required
                        name="cost"
                        type="number"
                        defaultValue={(entry?.cents ?? 0) / 100}
                        readOnly={entry?.done}
                        min="0"
                        step=".01"
                      />
                    </label>
                    <button disabled={busy}>
                      {revision
                        ? "Resubmit changes"
                        : entry
                          ? "Save changes"
                          : "Save task"}
                    </button>
                    {entry && (
                      <button
                        type="button"
                        className="secondary"
                        onClick={() => {
                          setEntry(undefined);
                          setRevision(undefined);
                          setError("");
                        }}
                      >
                        Cancel edit
                      </button>
                    )}
                    <p>
                      Claim amounts stay separate. Saving tasks never places
                      orders.
                    </p>
                  </form>
                )}
              </main>
            </>
          )}
        </>
      )}
    </>
  );
}
