let csrf = "";

export type Session = { remaining: number; user: string; role: string; csrf: string; recovery_confirmed?: boolean; recovery_key?: string };
export type Run = {
  result: string; finished: string; files?: number; checked?: number; snapshot?: string;
  errors?: number | { path: string; error: string }[]; error?: string;
};
export type Account = {
  id: string; name: string; type: string; auth: string | null; source: string; running: string | null; queued: string[];
  progress: { files:number; bytes:number };
  adp?: boolean; remember?: boolean;
  last_success: string | null; last_run: Run | null; last_verify: Run | null;
};
export type Snapshot = {
  id: string; finished: string; status: string; files: number; size: number;
  errors: { path: string; error: string }[]; skipped: string[];
};
export type Item = { captions?:string | null; path: string; size: number; mtime: number; media: "image" | "video" | "file" };
export type Listing = { folders: string[]; files: Item[]; total: number };

export async function call<T>(url: string, body?: unknown): Promise<T> {
  const response = await fetch(url, {
    method: body === undefined ? "GET" : "POST",
    headers: { "content-type": "application/json", "x-csrf-token": csrf },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : `Fehler ${response.status} (Eingaben prüfen)`);
  }
  if (data?.csrf) csrf = data.csrf;
  return data as T;
}

export const query = (values: Record<string, string | number | boolean>) =>
  new URLSearchParams(Object.entries(values).map(([k, v]) => [k, String(v)])).toString();
