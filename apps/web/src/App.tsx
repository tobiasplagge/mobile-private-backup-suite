import { FormEvent, useCallback, useEffect, useState } from "react";
import { Account, call, Session } from "./api";
import { Archive } from "./Archive";
import { GoogleConnect } from "./Google";

export const when = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleString("de-DE") : "noch nie";

export function useError() {
  const [error, setError] = useState("");
  const run = useCallback(async (action: () => Promise<unknown>) => {
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);
  return [error, run] as const;
}

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [setUp, setSetUp] = useState<boolean | null>(null);

  useEffect(() => {
    call<{ set_up: boolean }>("/api/status").then((s) => setSetUp(s.set_up));
    call<Session>("/api/session").then(setSession).catch(() => undefined);
  }, []);

  if (setUp === null) return <p className="center">Lädt …</p>;
  if (!session) return <Login setUp={setUp} done={(s) => { setSetUp(true); setSession(s); }} />;
  if (session.role === "admin" && !session.recovery_confirmed) {
    return <Recovery session={session} done={() => setSession({ ...session, recovery_confirmed: true })} />;
  }
  return <Main session={session} logout={() => call("/api/logout", {}).then(() => setSession(null))} />;
}

function Login({ setUp, done }: { setUp: boolean; done: (s: Session) => void }) {
  const [error, run] = useError();
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    run(async () => {
      const result = await call<Session>(setUp ? "/api/login" : "/api/setup", form);
      done({ ...(await call<Session>("/api/session")), recovery_key: result.recovery_key });
    });
  };
  return (
    <form className="card center" onSubmit={submit}>
      <h1>Mobile Private Backup Suite</h1>
      {!setUp && (
        <>
          <p>Ersteinrichtung. Der Einrichtungscode steht auf dem NAS in der Datei <code>setup-code.txt</code> im Secrets-Ordner.</p>
          <label>Einrichtungscode<input name="code" required autoComplete="off" /></label>
        </>
      )}
      <label>Benutzername<input name="username" required autoComplete="username" /></label>
      <label>
        Passwort{!setUp && " (mindestens 12 Zeichen)"}
        <input name="password" type="password" required minLength={setUp ? 1 : 12}
          autoComplete={setUp ? "current-password" : "new-password"} />
      </label>
      {error && <p className="error">{error}</p>}
      <button>{setUp ? "Anmelden" : "Einrichten"}</button>
    </form>
  );
}

function Recovery({ session, done }: { session: Session; done: () => void }) {
  const [key, setKey] = useState(session.recovery_key ?? "");
  const [value, setValue] = useState("");
  const [error, run] = useError();
  return (
    <div className="card center">
      <h1>Recovery-Key sichern</h1>
      <p><strong>Ohne diesen Schlüssel oder den Schlüssel auf dem NAS sind alle Sicherungen unlesbar.</strong> Er wird nur jetzt angezeigt. Bewahre ihn getrennt vom NAS auf.</p>
      {key ? <code className="key">{key}</code> : (
        <button onClick={() => run(async () => setKey((await call<{ recovery_key: string }>("/api/recovery/new", {})).recovery_key))}>
          Neuen Schlüssel erzeugen
        </button>
      )}
      <label>Zur Kontrolle die letzten 8 Zeichen eingeben<input value={value} onChange={(e) => setValue(e.target.value)} /></label>
      {error && <p className="error">{error}</p>}
      <button onClick={() => run(async () => { await call("/api/recovery/confirm", { value }); done(); })}>
        Schlüssel ist gesichert
      </button>
    </div>
  );
}

function Main({ session, logout }: { session: Session; logout: () => void }) {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [open, setOpen] = useState<Account | null>(null);
  const [error, run] = useError();
  const refresh = useCallback(() => run(async () => setAccounts(await call<Account[]>("/api/accounts"))), [run]);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 4000);
    return () => clearInterval(timer);
  }, [refresh]);

  return (
    <>
      <header>
        <button className="link" onClick={() => setOpen(null)}>Mobile Private Backup Suite</button>
        <span>{session.user} · <button className="link" onClick={logout}>Abmelden</button></span>
      </header>
      <main>
        <p className="note"><strong>Vorabversion 0.1.0:</strong> nur mit Testdaten verwenden.</p>
        {error && <p className="error">{error}</p>}
        {open ? <Archive account={open} /> : (
          <>
            <p className="note">
              Diese Ausbaustufe sichert Google Drive und Import-Ordner (z. B. einen entpackten Apple-Datenexport).
              Die direkte Verbindung zu iCloud ist <strong>noch nicht verfügbar</strong>.
            </p>
            <div className="grid">
              {accounts.map((a) => <Card key={a.id} account={a} admin={session.role === "admin"} open={() => setOpen(a)} refresh={refresh} />)}
            </div>
            {session.role === "admin" && <AddAccount done={refresh} />}
            {session.role === "admin" && <section className="card"><h2>Google Drive verbinden</h2><GoogleConnect done={refresh} /></section>}
          </>
        )}
      </main>
    </>
  );
}

function Card({ account: a, admin, open, refresh }: { account: Account; admin: boolean; open: () => void; refresh: () => void }) {
  const [error, run] = useError();
  const busy = a.running ?? a.queued[0];
  const start = (kind: string) => run(async () => { await call(`/api/accounts/${a.id}/jobs/${kind}`, {}); refresh(); });
  return (
    <section className="card">
      <h2>{a.name}</h2>
      <p>Quelle: {a.source}</p>
      <p>Letzter Lauf: {when(a.last_run?.finished)} {a.last_run && <Badge value={a.last_run.result} />}</p>
      <p>Letzte vollständige Sicherung: {when(a.last_success)}</p>
      {a.last_run && <p>{a.last_run.files ?? 0} Dateien{typeof a.last_run.errors === "number" && a.last_run.errors > 0 && `, ${a.last_run.errors} Fehler`}{a.last_run.error && ` (${a.last_run.error})`}</p>}
      <p>Letzte Prüfung: {when(a.last_verify?.finished)} {a.last_verify && <Badge value={a.last_verify.result} />}</p>
      {Array.isArray(a.last_verify?.errors) && a.last_verify.errors.length > 0 && (
        <ul className="error">{a.last_verify.errors.slice(0, 20).map((e, i) => <li key={i}>{e.path || "Manifest"}: {e.error}</li>)}</ul>
      )}
      {a.auth === "REAUTH_REQUIRED" && (
        <>
          <p className="error">Google-Anmeldung abgelaufen. Es wird nicht gesichert.</p>
          {admin && <details><summary>Neu anmelden</summary><GoogleConnect accountId={a.id} done={refresh} /></details>}
        </>
      )}
      {busy && <p className="note">{busy === "verify" ? "Prüfung" : "Sicherung"} läuft …</p>}
      {error && <p className="error">{error}</p>}
      <div className="row">
        <button onClick={open}>Daten ansehen</button>
        {admin && <button disabled={!!busy} onClick={() => start("backup")}>Jetzt sichern</button>}
        {admin && <button disabled={!!busy} onClick={() => start("verify")}>Jetzt prüfen</button>}
      </div>
    </section>
  );
}

export const Badge = ({ value }: { value: string }) => (
  <span className={`badge ${value}`}>{{ COMPLETE: "vollständig", PARTIAL: "unvollständig", FAILED: "fehlgeschlagen" }[value] ?? value}</span>
);

function AddAccount({ done }: { done: () => void }) {
  const [sources, setSources] = useState<string[]>([]);
  const [error, run] = useError();
  useEffect(() => { run(async () => setSources(await call<string[]>("/api/sources"))); }, [run]);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const element = event.currentTarget;
    run(async () => {
      await call("/api/accounts", Object.fromEntries(new FormData(element)));
      element.reset();
      done();
    });
  };
  return (
    <form className="card" onSubmit={submit}>
      <h2>Import-Ordner hinzufügen</h2>
      <p>Läuft sofort und danach täglich automatisch.</p>
      <label>Name<input name="name" required /></label>
      <label>
        Import-Ordner
        <select name="source" required>{sources.map((s) => <option key={s}>{s}</option>)}</select>
      </label>
      {sources.length === 0 && <p className="note">Noch kein Ordner im Import-Verzeichnis vorhanden.</p>}
      {error && <p className="error">{error}</p>}
      <button disabled={sources.length === 0}>Hinzufügen</button>
    </form>
  );
}
