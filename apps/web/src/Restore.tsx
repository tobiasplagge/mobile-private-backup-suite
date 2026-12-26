import { useEffect, useRef, useState } from "react";
import { type Snapshot, type Listing, call, query } from "./api";
import { bytes, Modal, Skeleton } from "./Panels";
import { when } from "./App";
import { Icon } from "./Icon";

export function Restore({base, snapshots, current, folder, close}: {
  base:string; snapshots:Snapshot[]; current:string; folder:string; close:()=>void
}) {
  const [id, setId] = useState(current);
  const [dir, setDir] = useState(folder);
  const [file, setFile] = useState("");
  const [step, setStep] = useState(1);
  const [offset,setOffset] = useState(0);
  const [listing,setListing] = useState<Listing|null>(null);
  const [error,setError] = useState(false);
  const root = base + "/snapshots/" + id;
  const snapshot = snapshots.find(s => s.id === id)!;
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {heading.current?.focus();}, [step,dir,offset]);
  useEffect(() => {
    if (step !== 2) return;
    let active = true;
    setError(false);
    call<Listing>(root+"/items?"+query({folder:dir,offset})).then(data => {
      if (active) setListing(data);
    }).catch(() => {if (active) setError(true);});
    return () => {active = false;};
  }, [root,dir,offset,step]);
  function browse(path:string, skip=0) {
    setListing(null);
    setFile("");
    setOffset(skip);
    setDir(path);
  }
  const download = file ? root+"/content?"+query({path:file,download:true}) : root+"/zip?"+query({folder:dir});
  return <Modal title="Wiederherstellung" close={close}>
    <h2 tabIndex={-1} ref={heading}>{step} / 3 · {["Sicherungsstand wählen","Ordner oder Datei wählen","Download prüfen"][step-1]}</h2>
    {step === 1 && <label>Sicherungsstand für den Export
      <select value={id} onChange={e => {setId(e.target.value); browse("");}}>
        {snapshots.map(s => <option key={s.id} value={s.id}>{when(s.finished)} · {bytes(s.size)}</option>)}
      </select>
    </label>}
    {snapshot.status !== "COMPLETE" && <p className="error">Dieser Stand ist unvollständig. Fehlende Dateien sind im Export nicht enthalten.</p>}
    {snapshot.skipped.length > 0 && <p>Dieser Stand enthält ausgelassene Einträge.</p>}
    {step === 2 && <>
      <p>Ordner /{dir}</p>
      {dir && <button onClick={() => browse(dir.split("/").slice(0,-1).join("/"))}>Eine Ebene höher</button>}
      {error ? <p role="alert">Ordner konnte nicht geladen werden.</p> : !listing ? <Skeleton/> :
        <div className="picker">
          <button aria-pressed={!file} onClick={() => setFile("")}>Gesamten Ordner als ZIP wählen</button>
          {listing.folders.map(f => <button key={f} onClick={() => browse(f)}><Icon name="folder"/>{f.split("/").pop()}</button>)}
          {listing.files.map(f => <button key={f.path} onClick={() => setFile(f.path)} aria-pressed={file===f.path}>
            <Icon name="file"/>{f.path.split("/").pop()} · {bytes(f.size)}</button>)}
          {offset>0 && <button onClick={() => browse(dir,offset-200)}>Vorherige Dateien</button>}
          {offset+200<listing.total && <button onClick={() => browse(dir,offset+200)}>Weitere Dateien</button>}
        </div>}
    </>}
    {step === 3 && <>
      <p>{when(snapshot.finished)}</p><strong>{file || "Ordner /"+dir+" inklusive Unterordnern"}</strong>
      <p>Der Browser speichert den Download unverschlüsselt. Die Quelle und das Archiv bleiben unverändert.</p>
    </>}
    <div className="row">
      {step>1 && <button onClick={() => setStep(step-1)}>Zurück</button>}
      {step<3 ? <button className="primary" disabled={step===2 && (!listing || error || (!listing.total && !listing.folders.length))}
        onClick={() => setStep(step+1)}>Weiter</button> :
        <a className="button" href={download}><Icon name="down"/>{file ? "Datei" : "ZIP"} herunterladen</a>}
    </div>
  </Modal>;
}
