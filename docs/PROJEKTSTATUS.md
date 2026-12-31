# Projektstatus – Initialisierungspaket
Datum der ursprünglichen Analyse: 25.12.2026.

**Erledigt (Planung):** Upstream-Analyse ausgewählter Release-Quelldateien; technische Spezifikation; 20 Arbeitspakete (später auf 27 erweitert, ADR-0002/0003); AGENTS.md; Rollen- und Skill-Anweisungen; Public-Repo-Sicherheitsplan.

**Nicht erledigt:** Remote-Repo-Erstellung, GitHub-Issues/Settings, vollständige Commit-Pins, Lizenzfreigabe der Suite, lauffähiger Code, Docker-Images, Live-Apple-Test, Build, Sicherheits-Audit und Recovery-Test. Ein GitHub-Login war für die Erstellung erforderlich; der Nutzer hat anschließend die lokale Projektübergabe gewählt.

**Ziel:** öffentliches Repository `tobiasplagge/mobile-private-backup-suite`. Installation privat, keine iCloud-Daten in Git. Zuerst IBS-001/002, erst danach produktive Integrationsarbeit. Neue Agenten dürfen keine abgearbeiteten Pakete vortäuschen.

## Stand Umsetzung (25.12.2026)
Erste Ausbaustufe laut ADR-0004: lokal unter Windows getestet (pytest, Ruff, mypy, UI-Test). Nicht getestet: Container, Compose, NAS, Linux, Videowiedergabe im Browser. Kein Security-Review, keine CI, kein Apple-Zugriff. Kein Arbeitspaket ist abgeschlossen.

## Ergänzung 26.12.2026
Umbenannt in Mobile Private Backup Suite. Google Drive nur lesend umgesetzt (ADR-0005, IBS-028), getestet ausschließlich gegen ein simuliertes Google. Egress-Prozess im Container ungetestet.

## GitHub (26.12.2026)
Privates Repository `tobiasplagge/mobile-private-backup-suite`, CI grün (Lauf 51937441696): Tests, Lint, Typprüfung, Web-Build, Container-Smoke- und Egress-Test. Image und Compose laufen im CI-Test auf GitHub (amd64); arm64 und ein echtes NAS sind ungetestet. Docker Hub eingerichtet, Version 0.1.0 veröffentlicht (amd64 und arm64). Kein Branch-Schutz, keine Code-Scans.

## Oberfläche (26.12.2026)
Neue Oberfläche unter dem Anzeigenamen „Mobile Backup“ (ADR-0006), umgesetzt mit ChatGPT, nachgeprüft mit Claude: 48 Tests, Ruff, mypy, Web-Build und der UI-Test (lokal, Windows, Python 3.14, nur als Administrator; nicht Teil der CI). WCAG 2.2 AA ist nicht nachgewiesen. Offen: absolute Höchstdauer für Sitzungen. Docker-Image 0.2.0 (Tag v0.2.0) enthält die neue Oberfläche.

## iCloud Fotos (27.12.2026)
Direkte, nur lesende Sicherung als Beta eingebaut (ADR-0007). Getestet nur gegen Nachstellungen; der Test mit dem Apple-Testkonto im Container steht aus. iCloud Drive fehlt.

## Offene Entscheidungen
- Suite-Lizenz MIT vorgeschlagen; bestätigen und Third-Party-Notices pflegen.
- Zielhardware/NAS, Speicher und Offsite-Ziel, Verschlüsselung/Key-Recovery.
- Apple-Testkonten und erlaubte Live-Testfenster; ADP/FIDO und Shared Library Coverage.
- Pinning der Runtime-/Dependency-Versionen erst nach Audit.
- Existenz und tatsächliche Sicherheitseinstellungen des Zielrepos nach Anlage überprüfen.
