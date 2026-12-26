# Betrieb auf dem NAS
**Stand:** Image und Compose laufen im CI-Test auf GitHub (amd64); arm64 und ein echtes NAS sind ungetestet. Nur mit Testdaten verwenden.

**Synology Container Manager** – [Einrichtung mit Speicherplan und Berechtigungen](synology/README.md) · [Einzelne Compose-Datei ohne lokalen Build](synology/docker-compose.yml)

1. Auf dem NAS unter `IBS_ROOT` die Ordner `archive state import tls` anlegen, dazu `IBS_SECRETS_DIR` auf einem anderen Volume oder Medium, Eigentümer = `IBS_UID:IBS_GID`, Rechte 700.
2. `deploy/example.env` nach `deploy/.env` kopieren und anpassen.
3. `docker compose -f deploy/compose.yaml --env-file deploy/.env up -d --build`
4. `https://<NAS>:8443` öffnen. Den angezeigten Zertifikats-Fingerprint mit dem Log von `web` vergleichen.
5. Einrichtungscode aus `IBS_SECRETS_DIR/setup-code.txt` eingeben, Recovery-Key getrennt vom NAS aufbewahren.
6. Daten (z. B. einen entpackten Apple-Datenexport) in einen Unterordner von `import/` legen und in der GUI hinzufügen.

Google Drive: [docs/GOOGLE-DRIVE.md](../docs/GOOGLE-DRIVE.md). Nur der Dienst `egress` hat Internetzugang, beschränkt auf zwei Google-Hosts.

## Wiederherstellung ohne NAS
Benötigt: Kopie des Ordners `archive` und den Recovery-Key (wird abgefragt, nie als Argument übergeben).

    PYTHONPATH=apps/worker python -m ibs_core.export <archive> <leerer-zielordner>

## Zu beachten
- Dateien in `import/` sind **unverschlüsselt**; verschlüsselt ist nur `archive` (und der Zustand in `state`).
- `IBS_SECRETS_DIR/master.key` entschlüsselt alles. Nicht zusammen mit `archive` auf dasselbe Zweitmedium kopieren.
- Für die Offsite-Kopie genügt `archive`; es ist bereits verschlüsselt.
- Eigenes Zertifikat: `tls/cert.pem` und `tls/key.pem` ersetzen und die Datei `tls/selfsigned` löschen.

## Image über GitHub nach Docker Hub
1. Auf Docker Hub das Repository `mobile-private-backup-suite` **zuerst selbst als privat** anlegen.
2. Dort ein Access Token mit Lese- und Schreibrecht erzeugen.
3. In GitHub unter *Settings → Secrets and variables → Actions*: Variable `DOCKERHUB_USERNAME`, Secret `DOCKERHUB_TOKEN`.
4. Version veröffentlichen: `git tag v0.2.0 && git push origin v0.2.0`. Der Ablauf testet, baut für amd64/arm64 und lädt hoch.
5. Auf dem NAS in `.env` `IBS_IMAGE=<name>/mobile-private-backup-suite:0.2.0` setzen, `docker login`, dann `docker compose ... pull` und `up -d --no-build`.
