import { Timeout } from "./Panels";
import { FormEvent, useState } from "react";
import { call } from "./api";
import { useError } from "./App";

type Flow = { remaining:number; flow_id: string; auth_url: string };

export function GoogleConnect({ accountId, done }: { accountId?: string; done: () => void }) {
  const [expired, setExpired] = useState(false);
  const [flow, setFlow] = useState<Flow | null>(null);
  const [error, run] = useError();

  const start = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setExpired(false);
    run(async () => setFlow(await call<Flow>("/api/google/start", { ...values, account_id: accountId ?? null })));
  };
  const finish = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    run(async () => {
      await call("/api/google/finish", { ...values, flow_id: flow!.flow_id });
      setFlow(null);
      done();
    });
  };

  if (flow) {
    return (
      <form key="finish" onSubmit={finish}>
        <Timeout seconds={flow.remaining} flowId={flow.flow_id} expire={() => {setFlow(null); setExpired(true);}}/>
        <ol>
          <li><a href={flow.auth_url} target="_blank" rel="noreferrer">Bei Google anmelden</a> und den Lesezugriff erlauben.</li>
          <li>Danach zeigt der Browser „Seite nicht erreichbar“. Das ist richtig so.</li>
          <li>Die komplette Adresse aus der Adresszeile kopieren (beginnt mit <code>http://127.0.0.1</code>) und hier einfügen.</li>
        </ol>
        <label>Kopierte Adresse<input name="redirect_url" required autoComplete="off" /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <div className="row">
          <button>Verbindung abschließen</button>
          <button type="button" onClick={() => setFlow(null)}>Abbrechen</button>
        </div>
      </form>
    );
  }
  return (
    <form key="start" onSubmit={start}>
      {expired && <p role="alert">Die Frist ist abgelaufen. Bitte erneut verbinden.</p>}
      <p>Nur lesender Zugriff. Client-ID und Secret stammen aus deinem eigenen Google-Cloud-Projekt (Typ „Desktop-App“).</p>
      {!accountId && <label>Name der Sicherung<input name="name" required /></label>}
      <label>Client-ID<input name="client_id" required={!accountId} autoComplete="off" /></label>
      <label>Client-Secret<input name="client_secret" type="password" required={!accountId} autoComplete="off" /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button>Weiter</button>
    </form>
  );
}
