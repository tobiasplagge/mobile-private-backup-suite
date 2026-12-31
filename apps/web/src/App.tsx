import mark from "../mark.svg";
import { bytes, errorText, events, Notifications, Skeleton, Storage, Timeout } from "./Panels";
import { Icon } from "./Icon";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Account, call, Session } from "./api";
import { ICloudConnect } from "./ICloud";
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
  return <>
    <Timeout seconds={session.remaining} expire={() => setSession(null)}/>
    {session.role === "admin" && !session.recovery_confirmed ? <Recovery session={session} done={() => setSession({ ...session, recovery_confirmed: true, recovery_key: undefined })} /> : <Main session={session} logout={() => call("/api/logout", {}).then(() => setSession(null))} />}
  </>;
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
      <img className="logo" src={mark} alt=""/><h1 tabIndex={-1}>Mobile Backup</h1>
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
      {error && <p role="alert" className="error">{error}</p>}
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
      <h1 tabIndex={-1}>Recovery-Key sichern</h1>
      <p><strong>Ohne diesen Schlüssel oder den Schlüssel auf dem NAS sind alle Sicherungen unlesbar.</strong> Er wird nur jetzt angezeigt. Bewahre ihn getrennt vom NAS auf.</p>
      {key ? <code className="key">{key}</code> : (
        <button onClick={() => run(async () => setKey((await call<{ recovery_key: string }>("/api/recovery/new", {})).recovery_key))}>
          Neuen Schlüssel erzeugen
        </button>
      )}
      <label>Zur Kontrolle die letzten 8 Zeichen eingeben<input value={value} onChange={(e) => setValue(e.target.value)} /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button onClick={() => run(async () => { await call("/api/recovery/confirm", { value }); done(); })}>
        Schlüssel ist gesichert
      </button>
    </div>
  );
}

function Main({ session, logout }: { session: Session; logout: () => void }) {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [view, setView] = useState<"home" | "sources" | "archive" | "notifications">("home");
  const [compact, collapse] = useState(false);
  const [paused, pause] = useState(false);
  const [message, announce] = useState("");
  const previous = useRef<Account[] | null>(null);
  const sequence = useRef(0);
  const [selected, select] = useState("");
  const [dark, toggle] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches);
  const [ready, setReady] = useState(false);
  const admin = session.role === "admin";
  const active = accounts.find(a => a.id === selected) ?? accounts[0];
  const complete = accounts.filter(a => a.last_run?.result === "COMPLETE").length;
  const busy = accounts.filter(a => a.running || a.queued.length).length;
  const issues = accounts.filter(a => a.auth === "REAUTH_REQUIRED" || a.last_verify?.result === "FAILED"
    || ["PARTIAL", "FAILED"].includes(a.last_run?.result ?? "")).length;
  const [error, run] = useError();
  const refresh = useCallback(() => run(async () => {
    const seq = ++sequence.current;
    const data = await call<Account[]>("/api/accounts");
    if (seq !== sequence.current) return;
    if (previous.current) {
      const known = new Set(events(previous.current).map(e => e.id+e.label+e.run.finished));
      const updates = events(data).filter(e => !known.has(e.id+e.label+e.run.finished));
      if (updates.length) announce(updates.map(e => e.name+" · "+e.label+" "+statusText(e.run.result)+" "+when(e.run.finished)).join(". "));
    }
    previous.current = data;
    setAccounts(data);
    setReady(true);
  }), [run]);

  useEffect(() => {
    if (paused) return;
    refresh();
    const timer = setInterval(refresh, 4000);
    return () => {clearInterval(timer); sequence.current++;};
  }, [refresh, paused]);

  useEffect(() => {
    document.querySelector<HTMLElement>("main h1")?.focus();
  }, [view]);

  const openArchive = (id:string) => {select(id); setView("archive");};
  const revision = events(accounts).map(e => e.id+e.run.finished).join();
  const done = () => { refresh(); setView("home"); };
  const add = admin && <button className="primary" onClick={() => setView("sources")}><Icon name="plus"/>Quelle hinzufügen</button>;
  return (
    <div className={compact ? "shell compact" : "shell"} data-theme={dark ? "dark" : "light"}>
      <a className="skip" href="#content">Zum Inhalt</a>
      <aside>
        <button aria-label="Mobile Backup" className="brand" onClick={() => setView("home")}>
          <img className="logo" src={mark} alt=""/><span>Mobile Backup</span>
        </button>
        <button className="collapse" aria-expanded={!compact} aria-label={compact ? "Menü erweitern" : "Menü einklappen"} onClick={() => collapse(!compact)}>
          <Icon name="menu"/><span>Menü einklappen</span>
        </button>
        <nav aria-label="Hauptnavigation">
          <button title="Übersicht" aria-current={view === "home" ? "page" : undefined} onClick={() => setView("home")}><Icon name="grid"/><span>Übersicht</span></button>
          <button title="Archiv" aria-current={view === "archive" ? "page" : undefined} onClick={() => setView("archive")}><Icon name="folder"/><span>Archiv</span></button>
          {admin && <button title="Quellen" aria-current={view === "sources" ? "page" : undefined} onClick={() => setView("sources")}><Icon name="plus"/><span>Quellen</span></button>}
          <button title="Mitteilungen" aria-current={view === "notifications" ? "page" : undefined} onClick={() => setView("notifications")}><Icon name="bell"/><span>Mitteilungen</span></button>
        </nav>
        <div className="foot"><Icon name="lock"/><span>Archiv verschlüsselt</span></div>
      </aside>
      <div className="workspace">
        <header>
          <span className="preview">Vorabversion · Nur Testdaten</span>
          <button className="bare live" aria-pressed={paused} aria-label={paused ? "Anzeige fortsetzen" : "Anzeige pausieren"}
            title={paused ? "Anzeige fortsetzen" : "Automatische Aktualisierung pausieren"} onClick={() => pause(!paused)}>
            <Icon name={paused ? "play" : "pause"}/><span>{paused ? "Anzeige fortsetzen" : "Anzeige pausieren"}</span>
          </button>
          <button className="bare" aria-label={dark ? "Helles Design" : "Dunkles Design"} onClick={() => toggle(!dark)}><Icon name={dark ? "sun" : "moon"}/></button>
          <strong className="user">{session.user}</strong>
          <button className="bare" onClick={logout} aria-label="Abmelden"><Icon name="exit"/><span>Abmelden</span></button>
        </header>
        <main id="content" tabIndex={-1}>
          <div className="sr" role="status">{message}</div>
          {paused && <div className="row paused">Anzeige pausiert. Sicherungen laufen weiter.<button onClick={refresh}>Einmal aktualisieren</button></div>}
          {view === "notifications" && <><h1 tabIndex={-1}>Aktivität</h1><Notifications accounts={accounts} open={openArchive}/></>}
          {error && <p role="alert" className="error">{error}</p>}
          {view === "home" && <>
            <div className="heading"><h1 tabIndex={-1}>Übersicht</h1>{add}</div>
            {!ready ? !error && <Skeleton/> : accounts.length ? <>
              <div className="metrics">
                <div><Icon name="layers"/><span>Quellen</span><strong>{accounts.length}</strong></div>
                <div><Icon name="shield"/><span>Letzter Lauf vollständig</span><strong>{complete} / {accounts.length}</strong></div>
                <div><Icon name="sync"/><span>Aktiv oder in Warteschlange</span><strong>{busy}</strong></div>
                <div><Icon name="clock"/><span>Handlungsbedarf</span><strong>{issues}</strong></div>
              </div>
              {admin && <Storage revision={revision}/>}
              <h2>Meine Sicherungen</h2>
              <div className="grid">
                {accounts.map(a => <Card key={a.id} account={a} admin={admin} open={() => openArchive(a.id)} refresh={refresh}/>)}
              </div>
            </> : <div className="card empty"><Icon name="folder"/><h2>Noch keine Sicherungen</h2>
              {admin ? "Füge einen Import-Ordner oder ein Google Drive als erste Quelle hinzu." : "Für dich sind noch keine Quellen freigegeben."}</div>}
          </>}
          {view === "sources" && admin && <>
            <h1 tabIndex={-1}>Quelle hinzufügen</h1>
            <p className="note">iCloud Fotos direkt (Beta) oder ein entpackter Apple-Datenexport. iCloud Drive wird noch nicht direkt gesichert.</p>
            <div className="grid">
              <section className="card"><h2><Icon name="cloud"/>iCloud Fotos verbinden</h2><ICloudConnect done={done}/></section>
              <AddAccount done={done}/>
              <section className="card"><h2><Icon name="cloud"/>Google Drive verbinden</h2><GoogleConnect done={done}/></section>
            </div>
          </>}
          {view === "archive" && <>
            <div className="heading"><h1 tabIndex={-1}>Archiv</h1>
              {active && <select aria-label="Quelle" value={active.id} onChange={e => select(e.target.value)}>
                {accounts.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select>}
            </div>
            {active ? <Archive key={active.id} account={active}/> : <p>Noch keine Quellen vorhanden.</p>}
          </>}
        </main>
      </div>
    </div>
  );
}

function Card({ account: a, admin, open, refresh }: { account: Account; admin: boolean; open: () => void; refresh: () => void }) {
  const [error, run] = useError();
  const busy = a.running ?? a.queued[0];
  const start = (kind: string) => run(async () => { await call(`/api/accounts/${a.id}/jobs/${kind}`, {}); refresh(); });
  return (
    <section className="card">
      <div className="source"><span className="symbol"><Icon name={a.type === "gdrive" || a.type === "icloud" ? "cloud" : "folder"}/></span>
        <div><h3>{a.name}</h3>Quelle: {a.source}</div>
        {a.last_run && <Badge value={a.last_run.result}/>}
      </div>
      <dl>
        <dt>Letzter Lauf</dt><dd>{when(a.last_run?.finished)}</dd>
        <dt>Letzte vollständige Sicherung</dt><dd>{when(a.last_success)}</dd>
        <dt>Dateien im letzten Lauf</dt><dd>{a.last_run?.files ?? "–"}</dd>
        <dt>Letzte Prüfung</dt><dd>{when(a.last_verify?.finished)} {a.last_verify && <Badge value={a.last_verify.result}/>}</dd>
      </dl>
      {typeof a.last_run?.errors === "number" && a.last_run.errors > 0 && <p className="error">{a.last_run.errors} Fehler</p>}
      {a.last_run?.error && <p className="error">{errorText(a.last_run.error)}</p>}
      {Array.isArray(a.last_verify?.errors) && a.last_verify.errors.length > 0 && (
        <ul className="error">{a.last_verify.errors.slice(0, 20).map((e, i) => <li key={i}>{e.path || "Manifest"}: {e.error}</li>)}</ul>
      )}
      {a.auth === "REAUTH_REQUIRED" && (
        <>
          <p className="error">{a.type === "icloud" ? "Apple" : "Google"}-Anmeldung abgelaufen. Es wird nicht gesichert.</p>
          {admin && <details><summary>Neu anmelden</summary>{a.type === "icloud"
            ? <ICloudConnect accountId={a.id} keep={a} done={refresh} /> : <GoogleConnect accountId={a.id} done={refresh} />}</details>}
        </>
      )}
      {busy && <div className="job">
        <progress aria-label={busy === "verify" ? "Prüfung" : "Sicherung"}/>
        <p role="status" className="note">{busy === "verify" ? "Prüfung" : "Sicherung"} {a.running ? "läuft …" : "wartet …"}</p>
        {a.running && <small>{a.progress.files} verarbeitet · {bytes(a.progress.bytes)}</small>}
      </div>}
      {error && <p role="alert" className="error">{error}</p>}
      <div className="row">
        <button className="primary" onClick={open}>Daten ansehen<Icon name="arrow"/></button>
        {admin && <button disabled={!!busy} onClick={() => start("backup")}>Jetzt sichern</button>}
        {admin && <button disabled={!!busy} onClick={() => start("verify")}>Jetzt prüfen</button>}
      </div>
    </section>
  );
}

const statusText = (value:string) => ({ COMPLETE:"vollständig", PARTIAL:"unvollständig", FAILED:"fehlgeschlagen" }[value] ?? value);

export const Badge = ({ value }: { value: string }) => (
  <span className={`badge ${value}`}>{statusText(value)}</span>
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
      <h2><Icon name="folder"/>Import-Ordner hinzufügen</h2>
      <p>Läuft sofort und danach täglich automatisch.</p>
      <label>Name<input name="name" required /></label>
      <label>
        Import-Ordner
        <select name="source" required>{sources.map((s) => <option key={s}>{s}</option>)}</select>
      </label>
      {sources.length === 0 && <p className="note">Noch kein Ordner im Import-Verzeichnis vorhanden.</p>}
      {error && <p role="alert" className="error">{error}</p>}
      <button disabled={sources.length === 0}>Hinzufügen</button>
    </form>
  );
}
