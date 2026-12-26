import { History, Modal, Skeleton, bytes as size } from "./Panels";
import { Restore } from "./Restore";
import { Icon } from "./Icon";
import { useEffect, useState } from "react";
import { Account, call, Item, Listing, query, Snapshot } from "./api";
import { Badge, useError, when } from "./App";

type Version = { snapshot: string; finished: string; size: number };
type Diff = { added: string[]; missing: string[]; changed: string[]; counts: Record<string, number>; partial: boolean };

const name = (path: string) => path.slice(path.lastIndexOf("/") + 1);

export function Archive({ account }: { account: Account }) {
  const base = `/api/accounts/${account.id}`;
  const [snapshots, setSnapshots] = useState<Snapshot[] | null>(null);
  const [current, setCurrent] = useState("");
  const [folder, setFolder] = useState("");
  const [search, setSearch] = useState("");
  const [gallery, setGallery] = useState(false);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<{url: string; data: Listing} | null>(null);
  const [restoring, restore] = useState(false);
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
  const itemsUrl = `${root}/items?${query({ folder, search, media: gallery, offset })}`;
  const listing = page?.url === itemsUrl ? page.data : null;
  useEffect(() => {
    let stale = false;
    if (current) run(async () => {
      const data = await call<Listing>(itemsUrl);
      if (!stale) setPage({url: itemsUrl, data});
    });
    return () => { stale = true; };
  }, [current, itemsUrl, run]);

  if (!snapshots) return error ? <p role="alert">{error}</p> : <Skeleton/>;
  const snapshot = snapshots.find((s) => s.id === current);
  if (!snapshot) return <p>Noch kein Sicherungsstand vorhanden.</p>;
  const go = (path: string) => { setFolder(path); setOffset(0); setSearch(""); };
  const choose = (id:string) => { setCurrent(id); go(""); setOther(""); setDiff(null); };
  const url = (kind: string, item: Item, extra: Record<string, string | boolean> = {}) =>
    `${root}/${kind}?${query({ path: item.path, ...extra })}`;

  return (
    <>
      <History snapshots={snapshots} current={current} choose={choose}/>
      <section className="card controls">
      <div className="row">
        <label>
          Sicherungsstand
          <select value={current} onChange={e => choose(e.target.value)}>
            {snapshots.map((s) => <option key={s.id} value={s.id}>{when(s.finished)} · {s.files} Dateien · {size(s.size)}{s.status === "PARTIAL" ? " · unvollständig" : ""}</option>)}
          </select>
        </label>
        <Badge value={snapshot.status} />
        <label>Suche<input placeholder="Dateiname …" type="search" value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0); }} /></label>
        <button onClick={() => { setGallery(!gallery); setOffset(0); }}><Icon name={gallery ? "folder" : "photo"}/>{gallery ? "Ordneransicht" : "Galerie"}</button>
        <button className="primary" onClick={() => restore(true)}><Icon name="down"/>Wiederherstellen</button>
        <a className="button" href={`${root}/zip?${query({ folder })}`} title="Die heruntergeladene Datei ist unverschlüsselt"><Icon name="down"/>Ordner als ZIP (unverschlüsselt)</a>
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
      </section>
      <div role="status" className="sr">{diff && `Vergleich: ${diff.counts.added} neu, ${diff.counts.changed} geändert, ${diff.counts.missing} fehlen.`}</div>
      {diff && (
        <section className="card">
          {([["added", "Neu"], ["changed", "Geändert"], ["missing", "Nicht mehr vorhanden"]] as const).map(([key, title]) => (
            <details key={key}><summary>{title}: {diff.counts[key]}</summary><ul>{diff[key].map((p) => <li key={p}>{p}</li>)}</ul></details>
          ))}
          {diff.partial && <p className="note">Ein Stand ist unvollständig. Fehlende Dateien wurden nicht unbedingt gelöscht.</p>}
        </section>
      )}
      <p className="crumb">
        <button className="link" onClick={() => go("")}>Start</button>
        {folder.split("/").filter(Boolean).map((part, i, all) => (
          <span key={i}> / <button className="link" onClick={() => go(all.slice(0, i + 1).join("/"))}>{part}</button></span>
        ))}
      </p>
      {error && <p role="alert" className="error">{error}</p>}
      {!listing && !error && <Skeleton label="Dateien werden geladen"/>}
      {listing && <>
      {!listing.total && !listing.folders.length && <p role="status">Keine Einträge in dieser Ansicht.</p>}
      {gallery ? (
        <div className="gallery">
          {listing.files.map((item) => (
            <button key={item.path} className="tile" onClick={() => setSelected(item)} title={item.path}>
              {item.media === "image" ? <img src={url("preview", item)} alt="" loading="lazy" onError={e => {e.currentTarget.hidden = true;}} /> : <span className="play">▶</span>}
              <span>{name(item.path)}</span><small>{size(item.size)} · {new Date(item.mtime*1000).toLocaleDateString("de-DE")}</small>
            </button>
          ))}
        </div>
      ) : (
        <table>
          <thead><tr><th>Name</th><th>Größe</th><th>Geändert</th></tr></thead>
          <tbody>
            {listing.folders.map((path) => <tr key={path}><td><button className="link" onClick={() => go(path)}><Icon name="folder"/>{name(path)}</button></td><td /><td /></tr>)}
            {listing.files.map((item) => (
              <tr key={item.path}>
                <td><button className="link" onClick={() => setSelected(item)}><Icon name={item.media === "image" ? "photo" : "file"}/>{search ? item.path : name(item.path)}</button></td>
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
      </>}
      {restoring && <Restore close={() => restore(false)} base={base} snapshots={snapshots} current={current} folder={folder}/>}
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
    <Modal title={item.path} close={close}>
        {item.media === "image" && !failed && <img src={url("preview", item, { large: true })} alt={name(item.path)} onError={() => setFailed(true)} />}
        {item.media === "video" && !failed && <video src={url("content", item)} controls autoPlay muted aria-label={item.path} onError={e => { if (e.target === e.currentTarget) setFailed(true); }}>
          {item.captions && <track kind="captions" label="Untertitel" src={url("content", {...item,path:item.captions})} default/>}
        </video>}
        {(item.media === "file" || failed) && <p className="note">Keine Ansicht im Browser möglich. Du kannst die Datei herunterladen.</p>}
        <a className="button" href={url("content", item, { download: true })}>Herunterladen (unverschlüsselt)</a>
        <h3>Versionen</h3>
        {error && <p role="alert" className="error">{error}</p>}
        <ul>
          {versions.map((v) => (
            <li key={v.snapshot}>
              {when(v.finished)} · {size(v.size)} ·{" "}
              <a href={`${base}/snapshots/${v.snapshot}/content?${query({ path: item.path, download: true })}`}>Herunterladen</a>
            </li>
          ))}
        </ul>
    </Modal>
  );
}
