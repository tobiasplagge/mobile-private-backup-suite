# Mobile Backup
**Status: erste Ausbaustufe, nur für Testdaten.** Verschlüsselte Sicherung von [Google Drive](docs/GOOGLE-DRIVE.md) (nur gegen Simulation getestet) und Import-Ordnern mit HTTPS-GUI. Noch keine Verbindung zu iCloud; Container im CI auf amd64 getestet, arm64 und NAS ungetestet ([ADR-0004](docs/adr/0004-erste-ausbaustufe.md)).

Self-hosted, read-only Backup von Google Drive und aller erreichbaren iCloud-Daten außer Passwörtern (Umfang: ADR-0002, Wege teils noch unbelegt) mit Originaldateien, erreichbaren Metadaten, historischen Versionen, Multi-Account, lokaler Weboberfläche und Recovery ohne Apple-Verbindung. Nicht mit Apple oder Google verbunden oder von ihnen unterstützt.

Ziel: öffentliches Repository `tobiasplagge/mobile-private-backup-suite`, private Installation. Kein Remote-Repo in diesem Paket angelegt. Lizenz: [MIT](LICENSE). Upstream: icloudpd 1.36.2 / rclone 1.76.1 (untersuchte Kandidaten, keine geprüften Build-Pins).

## Einstieg in VS Code
1. Projektordner öffnen. In Agent Customizations prüfen, dass die Agenten und Skills für den gewählten Harness erkannt werden.
2. AGENTS.md, docs/TEAM-WORKFLOW.md und project/tasks.json lesen.
3. Projektleitungs-Agent auswählen bzw. START-HERE.md als initialen Prompt verwenden.
4. Mit IBS-001/002 beginnen. Vor Apple-Livetests explizit isoliertes Testkonto und Zustimmung einholen.
5. Status und Handoffs unter project/ pflegen. Nicht ausgeführte Tests nicht als bestanden markieren.

## Oberfläche
Die [Offline-Galerie](docs/screenshots/GUI.html) zeigt 13 Ansichten mit Testdaten. Die Pause in der Kopfzeile betrifft nur die Anzeige. Administratoren sehen die gesamte Belegung des Archiv-Volumes. Im Archiv zeigt die Zeitachse die logische Größe je Sicherungsstand. Der Assistent exportiert eine Datei oder einen Ordner als unverschlüsselten Browser-Download. [Details zu Zeitlimits und Medien](docs/adr/0006-anzeige-und-fristen.md) · [WCAG-Prüfung](docs/qa/WCAG-2.2-AA.md).

## Dokumente
- [Projektstatus](docs/PROJEKTSTATUS.md)
- [Upstream-Analyse](docs/UPSTREAM-ANALYSE.md)
- [Technische Spezifikation](docs/TECHNISCHE-SPEZIFIKATION.md)
- [28 Arbeitspakete](docs/ENTWICKLUNGSARBEITSPAKETE.md)
- [Team-Workflow](docs/TEAM-WORKFLOW.md)
- [GitHub-/Security-Plan](docs/GITHUB-SECURITY.md)
- [Agenten und Skills](docs/AGENTEN-SKILLS.md)

## Build / Tests / Deployment
Voraussetzungen: Python 3.14, Node 26. Befehle in Git Bash unter Windows (Linux: `.venv/bin/` statt `.venv/Scripts/`).

    py -3.14 -m venv .venv
    .venv/Scripts/python -m pip install --require-hashes -r requirements-dev.lock
    .venv/Scripts/python -m pytest
    .venv/Scripts/ruff check .
    .venv/Scripts/mypy
    (cd apps/web && npm ci && npm run build)

Lokal starten (zwei Terminals, aus dem Projektordner), dann https://localhost:8443 öffnen:

    PYTHONPATH=apps/worker .venv/Scripts/python -m ibs_core.service
    PYTHONPATH=apps/api .venv/Scripts/python -m ibs_web.gateway

Daten liegen unter `data/` (Testdaten nach `data/import/<name>/`), der Einrichtungscode in `data/secrets/setup-code.txt`.
UI-Test gegen eine frische Instanz (statt `ibs_core.service`: `python tests/e2e_core_fake.py data`) mit `data/import/Testexport` (genau drei Bilder unter `Fotos/`, darunter `abend.heic`): `python tests/e2e_ui.py data <screenshot-ordner>`.

**Synology DSM 7** – [Schritt-für-Schritt-Anleitung](deploy/synology/README.md) · [Docker-Compose-Vorlage](deploy/synology/docker-compose.yml)

NAS/Docker: [deploy/README.md](deploy/README.md).

## Sicherheit
Siehe SECURITY.md; persönliche Apple-Daten und Session-Tokens verbleiben außerhalb des Git-Verzeichnisses. Niemals Backup-Originale ändern. Keine Cloud-Löschfunktionen.
