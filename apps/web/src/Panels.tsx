import { useEffect, useRef, useState, type ReactNode } from "react";
import { call, type Account, type Snapshot } from "./api";
import { Icon } from "./Icon";
import { Badge, when } from "./App";

export const errorText = (code: string) => ({
  REAUTH_REQUIRED: "Bitte neu anmelden.",
  ADP_APPROVAL_REQUIRED: "Freigabe auf dem Apple-Gerät fehlt. „Jetzt sichern“ wählen und dort bestätigen.",
}[code] ?? code);

export function bytes(value: number) {
  const scale = Math.min(5, Math.floor(Math.log10(Math.max(value, 1)) / 3));
  return (value / 1000 ** scale).toLocaleString("de-DE", {maximumFractionDigits: 1})
    + " " + ["B", "KB", "MB", "GB", "TB", "PB"][scale];
}

export function Skeleton({label = "Daten werden geladen"}: {label?: string}) {
  return <div role="status" className="skeleton"><span>{label} …</span><i/><i/><i/></div>;
}

export function Modal({title, close, children}: {title: string; close: () => void; children: ReactNode}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = ref.current!;
    const trigger = document.activeElement;
    node.showModal();
    return () => {
      node.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({preventScroll:true});
    };
  }, []);
  return <dialog ref={ref} aria-label={title} onCancel={close}
    onClick={e => { if (e.target === e.currentTarget) close(); }}>
    <div className="card viewer">
      <div className="row"><strong>{title}</strong><button type="button" onClick={close}>Schließen</button></div>
      {children}
    </div>
  </dialog>;
}

export function Timeout({seconds, flowId, url = "/api/google/extend", title = "Google-Verbindung abschließen", expire}:
  {seconds:number; flowId?:string; url?:string; title?:string; expire:()=>void}) {
  const [deadline, setDeadline] = useState(() => Date.now() + seconds * 1000);
  const [warn, setWarn] = useState(false);
  const [error, setError] = useState(false);
  const expireRef = useRef(expire);
  expireRef.current = expire;
  useEffect(() => {
    const warning = setTimeout(() => setWarn(true), Math.max(0,deadline - Date.now() - 120000));
    const end = setTimeout(() => expireRef.current(), Math.max(0,deadline - Date.now()));
    return () => { clearTimeout(warning); clearTimeout(end); };
  }, [deadline]);
  async function extend() {
    try {
      const result = await call<{remaining:number}>(flowId ? url : "/api/session/extend",
        flowId ? {flow_id:flowId} : {});
      setDeadline(Date.now() + result.remaining * 1000);
      setError(false);
      setWarn(false);
    } catch { setError(true); }
  }
  if (!warn) return null;
  return <Modal title={flowId ? title : "Sitzung läuft ab"} close={() => setWarn(false)}>
    <p role="alert">Die Frist endet um {new Date(deadline).toLocaleTimeString("de-DE")}.
      {flowId && " Die Verlängerung gilt nur für den lokalen Anmeldevorgang."}</p>
    {error && <p role="alert">Verlängerung fehlgeschlagen. Versuche es erneut.</p>}
    <button type="button" className="primary" onClick={extend}>Jetzt verlängern</button>
  </Modal>;
}

type Disk = { used:number; free:number; total:number };
export function Storage({revision}: {revision:string}) {
  const [disk, setDisk] = useState<Disk | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    call<Disk>("/api/storage").then(data => {
      if (active) {setDisk(data); setFailed(false);}
    }).catch(() => {if (active) setFailed(true);});
    return () => {active = false;};
  }, [revision]);
  if (failed) return <p className="note">Speicherwerte nicht verfügbar.</p>;
  if (!disk || !disk.total) return <Skeleton label="Speicher wird ermittelt"/>;
  const pct = 100 * disk.used / disk.total;
  return <section className="card volume">
    <svg viewBox="0 0 110 110" aria-hidden="true">
      <circle cx="55" cy="55" r="46" stroke="var(--line)"/>
      <circle cx="55" cy="55" r="46" pathLength="100" stroke="var(--accent)"
        strokeDasharray={pct + " 100"} transform="rotate(-90 55 55)"/>
      <text x="55" y="61" textAnchor="middle">{Math.round(pct)} %</text>
    </svg>
    <div><h2>Archiv-Volume</h2><strong>{bytes(disk.free)} frei</strong>
      <p>{bytes(disk.used)} von {bytes(disk.total)} belegt</p>
      <small>Gesamtes Volume inklusive anderer Daten</small>
    </div>
  </section>;
}

export function History({snapshots, current, choose}: {
  snapshots:Snapshot[]; current:string; choose:(id:string)=>void
}) {
  const index = snapshots.findIndex(s => s.id === current);
  const start = Math.max(0, Math.min(index - 4, snapshots.length - 10));
  const recent = snapshots.slice(start, start + 10).reverse();
  const max = Math.max(1,...recent.map(s => s.size));
  return <section className="card trend">
    <div className="row"><h2>Sicherungsverlauf</h2><small>Dateigröße je Stand · ältester links</small></div>
    <div className="bars">
      {recent.map(s => <button key={s.id} aria-pressed={current === s.id} onClick={() => choose(s.id)}
        title={when(s.finished) + " · " + bytes(s.size)}>
        <svg aria-hidden="true" viewBox="0 0 60 60" preserveAspectRatio="none">
          <rect x="2" width="56" y={58-56*s.size/max} height={2+56*s.size/max} rx="2"/>
        </svg>
        <span className="sr">{s.status === "COMPLETE" ? "Vollständig" : "Unvollständig"} · {bytes(s.size)} · {new Date(s.finished).getFullYear()} · </span>
        <span>{new Date(s.finished).toLocaleDateString("de-DE",{day:"2-digit",month:"2-digit"})}<br/>{new Date(s.finished).toLocaleTimeString("de-DE")}</span>
      </button>)}
    </div>
    <div className="row timeline">
      <button disabled={index >= snapshots.length-1} onClick={() => choose(snapshots[index+1].id)}>Älter</button>
      <p role="status">{when(snapshots[index].finished)} · {bytes(snapshots[index].size)} · {snapshots[index].files} Dateien</p>
      <button disabled={index < 1} onClick={() => choose(snapshots[index-1].id)}>Neuer</button>
    </div>
  </section>;
}

export function events(accounts:Account[]) {
  return accounts.flatMap(a => [
    {label:"Sicherung", run:a.last_run}, {label:"Prüfung", run:a.last_verify}
  ].flatMap(({label,run}) => run ? [{id:a.id, name:a.name, label, run}] : []))
    .sort((a,b) => b.run.finished.localeCompare(a.run.finished));
}

export function Notifications({accounts,open}: {accounts:Account[]; open:(id:string)=>void}) {
  const list = events(accounts);
  return <section className="card notices">
    <h2><Icon name="bell"/>Mitteilungen</h2>
    <p className="note">Letzte Sicherung und letzte Prüfung je Quelle</p>
    {!list.length && <p>Es liegen noch keine Ergebnisse vor.</p>}
    {list.map(({id,name,label,run}) => <div className="event" key={id+label}>
      <div><strong>{name} · {label}</strong><p>{when(run.finished)}</p>
      {run.error && <p className="error">{errorText(run.error)}</p>}</div>
      <Badge value={run.result}/><button onClick={() => open(id)}>Archiv öffnen</button>
    </div>)}
  </section>;
}
