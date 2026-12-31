import { FormEvent, useState } from "react";
import { call } from "./api";
import { useError } from "./App";
import { Timeout } from "./Panels";

type Flow = { id?: string; flow_id?: string; remaining: number; phones: { id: number; number: string }[] };

export function ICloudConnect({ accountId, keep, done }:
  { accountId?: string; keep?: { adp?: boolean; remember?: boolean }; done: () => void }) {
  const [flow, setFlow] = useState<Flow | null>(null);
  const [expired, setExpired] = useState(false);
  const [adp, setAdp] = useState(keep?.adp ?? false);
  const [busy, setBusy] = useState(false);
  const [sms, setSms] = useState(false);
  const [error, run] = useError();
  const guarded = (action: () => Promise<void>) => {
    setBusy(true);
    run(action).finally(() => setBusy(false));
  };
  const finished = () => { setFlow(null); setSms(false); done(); };

  const start = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setExpired(false);
    guarded(async () => {
      const result = await call<Flow>("/api/icloud/start", {
        name: values.get("name") ?? "", apple_id: values.get("apple_id") ?? "",
        password: values.get("password"), adp, remember: values.get("remember") === "on",
        account_id: accountId ?? null,
      });
      form.reset();
      if (result.id) finished(); else setFlow(result);
    });
  };
  const finish = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const code = new FormData(event.currentTarget).get("code");
    guarded(async () => {
      await call("/api/icloud/finish", { flow_id: flow!.flow_id, code });
      finished();
    });
  };

  if (flow) {
    return (
      <form key="code" onSubmit={finish}>
        <Timeout seconds={flow.remaining} flowId={flow.flow_id} url="/api/icloud/extend" title="Apple-Anmeldung abschließen"
          expire={() => { setFlow(null); setExpired(true); }}/>
        <p>{sms ? "Gib den Code aus der SMS ein." : "Bestätige auf deinem Apple-Gerät und gib den angezeigten Code ein."}</p>
        <label>Bestätigungscode<input name="code" required inputMode="numeric" autoComplete="one-time-code" /></label>
        {!sms && flow.phones.map(phone => (
          <button key={phone.id} type="button" disabled={busy} onClick={() => guarded(async () => {
            await call("/api/icloud/sms", { flow_id: flow.flow_id, phone_id: phone.id });
            setSms(true);
          })}>Stattdessen SMS an {phone.number}</button>
        ))}
        {error && <p role="alert" className="error">{error}</p>}
        <div className="row">
          <button className="primary" disabled={busy}>Anmeldung abschließen</button>
          <button type="button" onClick={() => { setFlow(null); setSms(false); }}>Abbrechen</button>
        </div>
      </form>
    );
  }
  return (
    <form key="start" onSubmit={start}>
      {expired && <p role="alert">Die Frist ist abgelaufen. Bitte erneut verbinden.</p>}
      <p>Beta: nur mit einem Testkonto verwenden. Nur lesender Zugriff auf iCloud Fotos. Apple bietet dafür keine
        offizielle Schnittstelle. „Auf iCloud-Daten im Web zugreifen“ muss am Apple-Gerät eingeschaltet sein.</p>
      {!accountId && <label>Name der Sicherung<input name="name" required /></label>}
      {!accountId && <label>Apple-ID<input name="apple_id" type="email" required autoComplete="off" /></label>}
      <label>Apple-Passwort<input name="password" type="password" required autoComplete="off" /></label>
      <label className="check"><input type="checkbox" checked={adp} onChange={e => setAdp(e.target.checked)} />
        Erweiterter Datenschutz ist für dieses Konto aktiviert</label>
      {adp && <p className="note" role="status">Apple verlangt dann eine Freigabe auf deinem Gerät, sobald die
        bisherige abgelaufen ist. Bestätige sie innerhalb von zwei Minuten. Verpasst du das, fällt die Sicherung
        aus, bis zum nächsten Termin oder bis du „Jetzt sichern“ wählst und bestätigst. Vollautomatisch läuft die
        Sicherung damit voraussichtlich nicht.</p>}
      <label className="check"><input type="checkbox" name="remember" defaultChecked={keep?.remember} />
        Passwort verschlüsselt speichern, damit abgelaufene Sitzungen selbst erneuert werden</label>
      <p className="note">Ohne Speichern wird nur die Sitzung aufbewahrt. Läuft sie ab, meldest du dich hier neu an.
        Ein neuer Bestätigungscode kann in beiden Fällen nötig werden.</p>
      {error && <p role="alert" className="error">{error}</p>}
      <button disabled={busy}>{busy ? "Apple wird kontaktiert …" : "Bei Apple anmelden"}</button>
    </form>
  );
}
