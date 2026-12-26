# AGENTS.md — mobile-private-backup-suite

Status: Entwurf zur Projektinitialisierung, 25.12.2026.

## Mission und Geltungsbereich
Self-hosted, read-only Backup für autorisierte eigene Konten: iCloud und Google Drive (ADR-0005). Originalfotos, Videos, Live Photos, alle zugänglichen Asset-Metadaten und iCloud Drive archivieren, versionieren, verifizieren und lokal wiederherstellen. Zielumfang (ADR-0002) sind alle iCloud-/Gerätedaten außer Passwörtern und Schlüsselbund, zusätzlich Mail, Kalender, Kontakte, Notizen, Erinnerungen und ein lokales iPhone-/iPad-Backup; jeder Bereich gilt erst nach belegtem Spike als unterstützt. Keine Synchronisation mit Löschweitergabe. Die technische Spezifikation und die Arbeitspakete definieren den Umfang. Bei Widerspruch: Datenerhalt und Sicherheit vor Komfort.

## Verbindliche Regeln
- Keine Cloud-Schreiboperationen (Upload, Move, Rename, Trash, Delete), kein Sync/Move, kein `--auto-delete`, kein `--keep-icloud-recent-days`, kein `--delete-after-download`. Authentifizierungs-/lesende Query-POSTs sind zulässig; HTTP-Methode allein ist keine Policy. Expliziter Allowlist-Adapter, keine beliebigen Remote-Kommandos.
- Alle Ablagen (Blobs, Metadaten, Manifeste, Staging, Vorschauen, Offsite) sind verschlüsselt (ADR-0003); Verschlüsselung ist eine Hülle, der entschlüsselte Inhalt bleibt byte-identisch.
- Originalbytes sind unveränderlich. Kein `--set-exif-datetime`, keine HEIC-Konvertierung oder Neucodierung im Archiv. Derivate ausschließlich separat.
- Kein Überschreiben bereits bestätigter Blob- oder Manifestversionen. Keine automatische physische Löschung; Retention erst nach separatem ADR, Vorschau, Freigabe und unabhängiger Sicherung.
- Mandantengrenze = Account-UUID; jede Datenbankabfrage, Job, Secret, Storage-Operation und Restore muss autorisiert und accountgebunden sein. Keine kontenübergreifende Deduplizierung. Job-Lease pro Account/Provider. Keine Apple-ID als Dateipfad.
- Apple-Passwörter, Trust Tokens, Cookies, PCS-Cookies, MFA-Codes und signierte URLs niemals in Git, Logs, Telemetrie, CLI-Argumenten, Umgebungsvariablen oder Testfixtures. Niemals TLS-Verifikation abschalten; keine MFA-/ADP-Umgehung. Kein Live-Kontotest ohne ausdrückliche Freigabe und isoliertes Testkonto.
- Raw-Datensätze erhalten alle fachlichen Felder samt unbekannten/undekodierbaren Werten; Authentifizierungs-/Transportgeheimnisse eindeutig entfernen. Redaktionsmanifest und Herkunft dokumentieren. Geheimnisse nicht in Metadatenexporte übernehmen.
- Dateinamen und Inhalte aus der Quelle sind nicht vertrauenswürdig. Keine Traversals, Symlinks, Pfadkollisionen, Shell-Interpolation, SSRF oder unsichere Archive/Parser. Strikte Output-Limits, Zeitlimits und isolierte Prozesse für ExifTool und Vorschauen.
- Backups nur bei abgeschlossener Inventarisierung, vollständigem Soll-Ist-Abgleich und dauerhafter Speicherung als erfolgreich melden. Teilstände sichtbar ausweisen; unvollständiges Listing darf keine Löschung markieren. Keine erfundenen Testresultate oder API-Fähigkeiten.
- Änderungen an Datenformat, Auth, Storage, Restore, Provider und Löschpolitik brauchen ADR, Negativtests und Review. Schemaänderungen rückwärtskompatibel mit Migrations-/Restore-Test.
- Abhängigkeiten ausschließlich aus nachvollziehbarer Quelle, fest gepinnt mit Hash/Digest. Keine automatischen ungeprüften Upstream-Updates. Lizenztexte und Third-Party-Notices pflegen.

## Repository-Struktur (Ziel)
```
apps/api/           FastAPI, RBAC, Jobs, Katalog, Restore
apps/worker/        Scheduler, Transfer, Integrität, Manifest
apps/web/           React/TypeScript
providers/photos/  typisierter Adapter + minimaler icloudpd-Patch
providers/drive/   Go-Reader um rclone-API; CLI-PoC optional
providers/gdrive/   Google Drive (nur lesend; derzeit apps/worker/ibs_core/gdrive.py)
providers/dav-imap/ Mail, Kalender, Kontakte (nur lesend)
providers/notes/    Notizen, Erinnerungen, Import von Apple-Datenexporten
providers/device/   lokales iPhone-/iPad-Backup
packages/contracts/ versionierte JSON-Schemas, Provider-Vertrag
db/migrations/      Alembic
deploy/             Compose, Containerfiles, Konfigurationsbeispiele
tests/              synthetic fixtures, contract, integration, recovery
docs/               Spezifikation, ADRs, Runbooks, Quellen, Security
.github/            CI, Dependabot, PR-Templates
```

## Arbeitsweise
1. Arbeitspaket-ID, Voraussetzungen, konkrete Akzeptanzkriterien und Risiken lesen. Bei unklarer Upstream-Fähigkeit zuerst einen Spike durchführen.
2. Kleine, nachvollziehbare Branches: `feat/IBS-xxx-...`, `fix/IBS-xxx-...`; keine Force-Pushes auf main. PR mit Tests, Repro-Schritten, Abweichungen und Lizenzfolgen. Keine Geheimnisse im PR.
3. Bevor Implementierung beginnt, Build-/Testbefehle in README ergänzen und CI verbindlich machen. Vorgesehene Prüfungen: Python pytest + Ruff + mypy, Go test ./... + go vet, TypeScript lint/typecheck + Vitest, Playwright, Compose smoke, Trivy/OSV/CodeQL; erst nach Implementierung als laufend bezeichnen.
4. Integration ausschließlich mit synthetischen/entpersonalisierten Fixtures; manuelle Apple-E2E-Suite opt-in, keine Apple-Secrets in öffentlichen CI-Runnern. Testbelege pro Provider, Version und Account-Modus.
5. Definition of Done: Akzeptanztests grün; Fehler- und Crashpfade getestet; Security- und Lizenzcheck; Metadatenabdeckung dokumentiert; Restore-Beleg; Logs ohne PII/Secrets; Doku und Changelog aktualisiert.
6. Maintainer muss Produktionsfreigabe, Änderung der Backup-Policy, Veröffentlichung und Lizenzwahl bestätigen. Öffentliches Repository ist das bestätigte Ziel; Veröffentlichung erst nach Secret-/Privacy-Review und Lizenzentscheidung. Produktivinstallation und Daten bleiben privat.

## Baselines
- icloudpd v1.36.2 (MIT) und rclone v1.76.1 (MIT) sind untersuchte Release-Kandidaten, keine Freigabe. Vollständige Commit-SHAs, Signaturen, Hashes, Abhängigkeitslizenzen und Advisories vor Build verifizieren.
- Patch minimal halten, keine divergierende komplette UI/Backup-Engine im Fork. Upstream-Patches bevorzugt zurückgeben. Jede neue Version durch Contract- und Restore-Regression prüfen.
- Vor erster produktiver Verbindung: Threat Model, Read-only-Negativtest, Backup-/Restore-E2E und Secret-Redaction-Test erforderlich.

## Agenten und Skills
- Einstieg: README.md, START-HERE.md, docs/TEAM-WORKFLOW.md, project/tasks.json.
- Rollen: .github/agents/*.agent.md; Skills: .agents/skills/, .github/skills/ und .claude/skills/ (identische Kopien für Codex, Copilot und Claude Code). Claude Code: Rollen in .claude/agents/, Einstieg über CLAUDE.md.
- Task/Handoff/ADR-Vorlagen: templates/. Projektstatus: docs/PROJEKTSTATUS.md.
- Public-Repo-Plan: docs/GITHUB-SECURITY.md. Keine privaten Konto-, Test- oder Backup-Daten im öffentlichen Repository; veröffentlichte GitHub-Sicherheitsfunktionen erst als aktiv beschreiben, wenn verifiziert.
