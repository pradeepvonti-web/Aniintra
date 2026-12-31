"use client";
import { useState, useEffect, FormEvent } from "react";
type Pet = {
  name: string;
  id: string;
  species: string;
  age: number;
  breed: string;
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
  const pet = pets.find((p) => p.id === id);
  async function request(
    path: string,
    key: string,
    body?: object,
    nonce?: string,
  ) {
    const res = await fetch("/v1" + path, {
      cache: "no-store",
      method: body ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + key,
        "Content-Type": "application/json",
        ...(nonce ? { "Idempotency-Key": nonce } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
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
  async function load(key: string, preferred?: string) {
    const list: Pet[] = await request("/pets", key);
    const pid = list.find((p) => p.id === preferred)?.id || list[0]?.id;
    const today = pid
      ? await request("/pets/" + pid + "/today", key)
      : undefined;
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
  function submit(e: FormEvent<HTMLFormElement>, mode: string) {
    e.preventDefault();
    const f = e.currentTarget,
      d = new FormData(f);
    void run(async () => {
      if (mode === "login") return load(String(d.get("key")).trim());
      if (mode === "pet") {
        const result = await request("/pets", token, {
          name: d.get("name"),
          species: d.get("species"),
          breed: d.get("breed") || "Unknown",
          age: Number(d.get("age")),
          cap: cents(d.get("limit")),
        });
        await load(token, result.id);
        return;
      }
      const payload = {
        kind: d.get("kind"),
        note: d.get("note"),
        due: d.get("due"),
        cents: cents(d.get("cost")),
      };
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
            onClick={() => {
              sessionStorage.removeItem("ani-key");
              sessionStorage.removeItem("ani-pet");
              location.reload();
            }}
          >
            Sign out
          </button>
        )}
      </header>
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
              <button onClick={() => setAdding(!adding)}>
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
          </nav>
          {adding && (
            <form onSubmit={(e) => submit(e, "pet")}>
              <h2>Pet profile</h2>
              <label>
                Name
                <input name="name" required maxLength={60} />
              </label>
              <label>
                Species
                <input name="species" required maxLength={30} />
              </label>
              <label>
                Breed
                <input name="breed" maxLength={80} />
              </label>
              <label>
                Age in years
                <input name="age" type="number" min="0" max="150" required />
              </label>
              <label>
                Monthly cap ($, optional)
                <input name="limit" type="number" min="0" step=".01" />
              </label>
              <button disabled={busy}>Save pet</button>
            </form>
          )}
          {summary && pet && (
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
                      {owner && !e.done && (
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
                  <form key={id} onSubmit={(e) => submit(e, "event")}>
                    <h2>New care task</h2>
                    <label>
                      Category
                      <select name="kind">
                        {kinds.map((k) => (
                          <option key={k}>{k}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Due date
                      <input
                        name="due"
                        defaultValue={summary.date}
                        required
                        type="date"
                      />
                    </label>
                    <label>
                      Note
                      <input name="note" required maxLength={500} />
                    </label>
                    <label>
                      Amount ($)
                      <input
                        required
                        name="cost"
                        type="number"
                        defaultValue="0"
                        min="0"
                        step=".01"
                      />
                    </label>
                    <button disabled={busy}>Save task</button>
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
