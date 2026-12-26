import { useEffect, useState } from "react";
import { Account, call, Item, Listing, query, Snapshot } from "./api";
import { Badge, useError, when } from "./App";

type Version = { snapshot: string; finished: string; size: number };
type Diff = { added: string[]; missing: string[]; changed: string[]; counts: Record<string, number>; partial: boolean };

const size = (bytes: number) => {
  const step = bytes >= 1e9 ? [1e9, "GB"] : bytes >= 1e6 ? [1e6, "MB"] : [1e3, "KB"];
  return `${(bytes / (step[0] as number)).toLocaleString("de-DE", { maximumFractionDigits: 1 })} ${step[1]}`;
};
const name = (path: string) => path.slice(path.lastIndexOf("/") + 1);

export function Archive({ account }: { account: Account }) {
  const base = `/api/accounts/${account.id}`;
  const [snapshots, setSnapshots] = useState<Snapshot[] | null>(null);
  const [current, setCurrent] = useState("");
  const [folder, setFolder] = useState("");
  const [search, setSearch] = useState("");
  const [gallery, setGallery] = useState(false);
  const [offset, setOffset] = useState(0);
  const [listing, setListing] = useState<Listing>({ folders: [], files: [], total: 0 });
  const [selected, setSelected] = useState<Item | null>(null);
  const [other, setOther] = useState("");
  const [diff, setDiff] = useState<Diff | null>(null);
  const [error, run] = useError();

  useEffect(() => {
    run(async () => {
      const list = await call<Snapshot[]>(`${base}/snapshots`);
      setSnapshots(list);
      setCurrent(list[0]?.id ?? "");
    });
  }, [base, run]);

  const root = `${base}/snapshots/${current}`;
  useEffect(() => {
    if (current) run(async () => setListing(await call<Listing>(`${root}/items?${query({ folder, search, media: gallery, offset })}`)));
  }, [current, root, folder, search, gallery, offset, run]);

  if (!snapshots) return <p>Lädt … {error}</p>;
  const snapshot = snapshots.find((s) => s.id === current);
  if (!snapshot) return <p>Noch kein Sicherungsstand vorhanden.</p>;
  const go = (path: string) => { setFolder(path); setOffset(0); setSearch(""); };
  const url = (kind: string, item: Item, extra: Record<string, string | boolean> = {}) =>
    `${root}/${kind}?${query({ path: item.path, ...extra })}`;

  return (
    <>
      <h1>{account.name}</h1>
      <div className="row">
        <label>
          Sicherungsstand
          <select value={current} onChange={(e) => { setCurrent(e.target.value); go(""); setDiff(null); }}>
            {snapshots.map((s) => <option key={s.id} value={s.id}>{when(s.finished)} · {s.files} Dateien · {size(s.size)}{s.status === "PARTIAL" ? " · unvollständig" : ""}</option>)}
          </select>
        </label>
        <Badge value={snapshot.status} />
        <label>Suche<input type="search" value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0); }} /></label>
        <button onClick={() => { setGallery(!gallery); setOffset(0); }}>{gallery ? "Ordneransicht" : "Galerie"}</button>
        <a className="button" href={`${root}/zip?${query({ folder })}`} title="Die heruntergeladene Datei ist unverschlüsselt">Ordner als ZIP (unverschlüsselt)</a>
      </div>
      {snapshot.errors.length > 0 && (
        <details><summary>{snapshot.errors.length} nicht gesicherte Einträge</summary>
          <ul>{snapshot.errors.map((e) => <li key={e.path}>{e.path}: {e.error}</li>)}</ul></details>
      )}
      {snapshot.skipped.length > 0 && (
        <details><summary>{snapshot.skipped.length} bewusst nicht gesicherte Einträge</summary>
          <ul>{snapshot.skipped.map((s, i) => <li key={i}>{s}</li>)}</ul></details>
      )}
      {snapshots.length > 1 && (
        <div className="row">
          <label>
            Vergleichen mit
            <select value={other} onChange={(e) => { setOther(e.target.value); setDiff(null); }}>
              <option value="">– Stand wählen –</option>
              {snapshots.filter((s) => s.id !== current).map((s) => <option key={s.id} value={s.id}>{when(s.finished)}</option>)}
            </select>
          </label>
          <button disabled={!other} onClick={() => run(async () => {
            const [old, neu] = [other, current].sort();
            setDiff(await call<Diff>(`${base}/compare?${query({ old, new: neu })}`));
          })}>Vergleichen</button>
        </div>
      )}
      {diff && (
        <section className="card">
          {([["added", "Neu"], ["changed", "Geändert"], ["missing", "Nicht mehr vorhanden"]] as const).map(([key, title]) => (
            <details key={key}><summary>{title}: {diff.counts[key]}</summary><ul>{diff[key].map((p) => <li key={p}>{p}</li>)}</ul></details>
          ))}
          {diff.partial && <p className="note">Ein Stand ist unvollständig. Fehlende Dateien wurden nicht unbedingt gelöscht.</p>}
        </section>
      )}
      <p>
        <button className="link" onClick={() => go("")}>Start</button>
        {folder.split("/").filter(Boolean).map((part, i, all) => (
          <span key={i}> / <button className="link" onClick={() => go(all.slice(0, i + 1).join("/"))}>{part}</button></span>
        ))}
      </p>
      {error && <p className="error">{error}</p>}
      {gallery ? (
        <div className="gallery">
          {listing.files.map((item) => (
            <button key={item.path} className="tile" onClick={() => setSelected(item)} title={item.path}>
              {item.media === "image" ? <img src={url("preview", item)} alt={name(item.path)} loading="lazy" /> : <span className="play">▶</span>}
              <span>{name(item.path)}</span>
            </button>
          ))}
        </div>
      ) : (
        <table>
          <thead><tr><th>Name</th><th>Größe</th><th>Geändert</th></tr></thead>
          <tbody>
            {listing.folders.map((path) => <tr key={path}><td><button className="link" onClick={() => go(path)}>📁 {name(path)}</button></td><td /><td /></tr>)}
            {listing.files.map((item) => (
              <tr key={item.path}>
                <td><button className="link" onClick={() => setSelected(item)}>{search ? item.path : name(item.path)}</button></td>
                <td>{size(item.size)}</td>
                <td>{when(new Date(item.mtime * 1000).toISOString())}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {listing.total > 200 && (
        <div className="row">
          <button disabled={offset === 0} onClick={() => setOffset(offset - 200)}>Zurück</button>
          <span>{offset + 1}–{Math.min(offset + 200, listing.total)} von {listing.total}</span>
          <button disabled={offset + 200 >= listing.total} onClick={() => setOffset(offset + 200)}>Weiter</button>
        </div>
      )}
      {selected && <Viewer item={selected} url={url} base={base} close={() => setSelected(null)} />}
    </>
  );
}

function Viewer({ item, url, base, close }: {
  item: Item; base: string; close: () => void;
  url: (kind: string, item: Item, extra?: Record<string, string | boolean>) => string;
}) {
  const [versions, setVersions] = useState<Version[]>([]);
  const [failed, setFailed] = useState(false);
  const [error, run] = useError();
  useEffect(() => {
    setFailed(false);
    run(async () => setVersions(await call<Version[]>(`${base}/versions?${query({ path: item.path })}`)));
  }, [base, item, run]);
  return (
    <div className="overlay" onClick={close}>
      <div className="card viewer" role="dialog" aria-label={item.path} onClick={(e) => e.stopPropagation()}>
        <div className="row"><strong>{item.path}</strong><button onClick={close}>Schließen</button></div>
        {item.media === "image" && !failed && <img src={url("preview", item, { large: true })} alt={name(item.path)} onError={() => setFailed(true)} />}
        {item.media === "video" && !failed && <video src={url("content", item)} controls autoPlay muted onError={() => setFailed(true)} />}
        {(item.media === "file" || failed) && <p className="note">Keine Ansicht im Browser möglich. Du kannst die Datei herunterladen.</p>}
        <a className="button" href={url("content", item, { download: true })}>Herunterladen (unverschlüsselt)</a>
        <h3>Versionen</h3>
        {error && <p className="error">{error}</p>}
        <ul>
          {versions.map((v) => (
            <li key={v.snapshot}>
              {when(v.finished)} · {size(v.size)} ·{" "}
              <a href={`${base}/snapshots/${v.snapshot}/content?${query({ path: item.path, download: true })}`}>Herunterladen</a>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
