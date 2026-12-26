# Mobile Backup
**Vorabversion 0.2.0. Nur mit Testdaten verwenden.** Keine unabhängige Sicherheitsprüfung, keine Gewähr.

Self-hosted, nur lesende, verschlüsselte Sicherung von Google Drive und Import-Ordnern mit HTTPS-Oberfläche.
**Noch keine Verbindung zu iCloud.** Google Drive ist nur gegen eine Simulation getestet. Geprüft auf amd64;
arm64 und echte NAS-Geräte sind ungetestet. Nicht mit Apple oder Google verbunden. Lizenz: MIT.

Für Synology DSM 7 gibt es eine [Anleitung mit fertiger Compose-Datei](https://github.com/tobiasplagge/mobile-private-backup-suite/tree/main/deploy/synology).

## Start
1. Ordner anlegen (Eigentümer = `user` unten, Rechte 700): `data/archive`, `data/state`, `data/import`, `data/tls`
   und auf einem **anderen** Datenträger ein Ordner für den Master-Key.
2. Diese `compose.yaml` anpassen (`<dockerhub-name>`, `1000:1000`, IP, Hostnamen, Pfade):

```yaml
x-app: &app
  image: <dockerhub-name>/mobile-private-backup-suite:0.2.0
  user: "1000:1000"
  read_only: true
  tmpfs: [/tmp]
  cap_drop: [ALL]
  security_opt: ["no-new-privileges:true"]
  restart: unless-stopped

services:
  core:
    <<: *app
    command: ["python", "-m", "ibs_core.service"]
    environment:
      IBS_ARCHIVE: /data/archive
      IBS_STATE: /data/state
      IBS_SECRETS: /data/secrets
      IBS_IMPORT: /data/import
      IBS_CORE_HOST: 0.0.0.0
      IBS_EGRESS_PROXY: http://egress:3128
    volumes:
      - ./data/archive:/data/archive
      - ./data/state:/data/state
      - /anderer/datentraeger/secrets:/data/secrets
      - ./data/import:/data/import:ro
    networks: [internal]
  egress:
    <<: *app
    command: ["python", "-m", "ibs_web.egress"]
    environment: {IBS_EGRESS_HOST: 0.0.0.0}
    networks: [internal, outbound]
  web:
    <<: *app
    command: ["python", "-m", "ibs_web.gateway"]
    environment:
      IBS_BIND: 0.0.0.0
      IBS_TLS: /data/tls
      IBS_CORE_URL: http://core:8081
      IBS_HOSTNAMES: nas.local,192.168.1.10
    volumes: ["./data/tls:/data/tls"]
    ports: ["192.168.1.10:8443:8443"]
    networks: [internal, lan]

networks:
  internal: {internal: true}
  lan: {}
  outbound: {}
```

3. `docker compose up -d`, dann `https://<NAS>:8443` öffnen (selbstsigniertes Zertifikat).
4. Den Einrichtungscode aus `setup-code.txt` im Secrets-Ordner eingeben und den **Recovery-Key getrennt vom NAS
   aufbewahren**. Gehen er und der Master-Key verloren, sind alle Sicherungen unlesbar.

## Google Drive
Eigenes Google-Cloud-Projekt mit aktivierter Drive API und OAuth-Client vom Typ „Desktop-App“. Den Status **vor**
der ersten Anmeldung auf „In production“ stellen. In der Oberfläche „Google Drive verbinden“ folgen.

## Enthaltene Software
Lizenzhinweise im Image unter `/app/THIRD-PARTY-NOTICES.md`.
