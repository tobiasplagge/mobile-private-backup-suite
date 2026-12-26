# Entwicklungsarbeitspakete — Mobile Private Backup Suite
Stand 25.12.2026. Jira/GitHub-Issue-fähiger Backlog. Status sämtlicher Pakete: geplant. Schätzungen als Größen S=1–2, M=3–5, L=6–10 Entwicklertage; Orientierung, keine Terminzusage. Abhängigkeiten sind Gates, nicht nur Reihenfolge.

| ID | Priorität | Größe | Thema | Abhängigkeiten |
|---|---|---|---|---|
| IBS-001 | P0 | S | Repository + CI-Grundregeln | Zugriff auf Zielrepo |
| IBS-002 | P0 | M | Upstream- und Lizenz-Audit | 001 |
| IBS-003 | P0 | L | Apple Auth/ADP-Spike | 002 |
| IBS-004 | P0 | L | Photos Raw-Metadaten-Spike | 002,003 |
| IBS-005 | P0 | L | Drive API/CLI-Spike | 002,003 |
| IBS-006 | P0 | M | Threat Model / Contracts | 003–005 |
| IBS-007 | P1 | M | DB, Schema und persistente Queue | 006 |
| IBS-008 | P1 | L | Immutable Storage/Ingest | 006,007,009 |
| IBS-009 | P1 | M | Secret Vault & Account Isolation | 006,007 |
| IBS-010 | P1 | L | Photos-Provider + Assetgraph | 004,008,009 |
| IBS-011 | P1 | L | Metadaten-Pipeline + Coverage | 004,008,010 |
| IBS-012 | P1 | L | Drive-Provider + Versionierung | 005,008,009 |
| IBS-013 | P1 | L | Scheduler, Retry, Reconciliation | 007–012 |
| IBS-014 | P1 | M | REST API, Auth, RBAC | 007,009,013 |
| IBS-015 | P1 | L | WebUI und MFA-Wizard | 014 |
| IBS-016 | P1 | L | Restore + DB-Rebuild | 008,010–012,014 |
| IBS-017 | P1 | M | Docker/NAS, Monitoring, Offsite | 013–016 |
| IBS-018 | P1 | L | E2E, Security, Release Gate | 001–017 |
| IBS-019 | P2 | M | Upstream-Update-Routine | 018 |
| IBS-020 | P2 | L | Optionale Erweiterungen | 018 |

## Issue-ready Details

### IBS-001 — Repository initialisieren
Ziel: öffentliche neue Suite, Historie getrennt von persönlichen Repos. Aufgaben: Owner und bereits bestätigte öffentliche Sichtbarkeit vor Anlage prüfen, LICENSE nach Entscheidung, AGENTS.md/Docs/README, CODEOWNERS gemäß tatsächlichen Maintainers, main-Branch-Regeln (PR, CI, Review, keine Force-Pushes), minimaler Workflow mit least privilege. GitHub-Plan-Einschränkungen dokumentieren. Keine bestehenden Repos ändern. Abnahme: Repo mit geprüfter Struktur, Policies, kein Secret, initiale Issues aus diesem Backlog, Doku auf main. Ergebnis: Link, Commit, nachweisbare Schutzregeln.

### IBS-002 — Upstream-/Lizenz-Audit
Vollständige Commit-SHAs hinter Tags ermitteln, Signaturen/Digests prüfen; alle benötigten Dateien und Abhängigkeiten lokal auditieren; Security/License/SBOM, Versionsmatrix. Patchset-Strategie, Upgrade-Test, Third-Party-Notices, Apple-Servicebedingungen prüfen. Abnahme: reproducible pinned sources, dokumentiertes Risiko, keine stillen Lizenzannahmen.

### IBS-003 — Auth-Spike
Autorisiertes Testkonto mit ADP aus/an (ggf. separate Accounts) und nur wenn vorhanden FIDO. SRP- und Fallbackpfade dokumentieren, MFA/Trust/PCS-Flows je Provider; prüfen, ob getrennte Sessions notwendig sind. Kein Passwort-Logging. Abnahme: Evidence-Matrix für Login/Reauth/Expiry/ADP, nachvollziehbare Negativfälle; UI-Ablauf und benötigte Secrets, Fehlerzustände und Runbook; bei keinem Testkonto „blocked“, kein simuliertes Erfolgsresultat.

### IBS-004 — Photos-Spike
Probe mit absichtlich präparierten Testassets (RAW/JPEG/ProRAW, Live, Edit, MOV, Hidden, Caption, GPS, Alben), kontrollierter Raw-Export auf Ebene Master/Asset, Album/Folder/Library und Variantenauflösung. Vergleiche mit Apple-UI sichtbaren Testdaten; Cloud-Checksums interpretieren, unknown binary Felder erhalten und Secret-Redaction testen. Abnahme: dokumentierte Feld-/Ressourcenmatrix, reproduzierbare sanitized Fixtures, Patchbedarf entschieden, fehlende Shared Albums/Personen separat sichtbar.

### IBS-005 — Drive-Spike
CLI lsjson/cat vs typisierten Go-Reader für Item-ID, ETag, DateCreated/Modified, Rohdaten und Download vergleichen; leere Ordner, Rename, same-size changes, Shared/Docs/Pakete, Quoten und Range-Verhalten testen. Abnahme: testbare Read-only-API, ID-/Revision-Stabilitätsbeleg oder Fallback, dokumentierte Lücken, keine Mutationsaufrufe, keine Annahme eines Remote-Hashes.

### IBS-006 — Architektur-/Security-Gate
ADRs zu Provider, Auth, Versionierung, Recovery, Scope, Schlüssel und read-only; versionierte JSON-Schemas/Provider-Contract, Capability-Status, Threat-Model mit Datenflüssen, Angriffspfaden, Schutzmaßnahmen, Review. Abnahme: Schema-Validierung, bewusst gewählte Architektur, schriftliche Risiken/Decisions, keine Produktion vor Freigabe.

### IBS-007 — DB und Queue
Alembic migrations, account-scope FK/Unique, versionierte Katalogmodelle, Lease/Fencing, idempotent Job-Start, Job states. PostgreSQL-Integration. Abnahme: Migrations-Test frisch+Upgrade, parallel gestartete Jobs führen nicht zu doppeltem Commit, cross-account FK/Query-Negativtest.

### IBS-008 — Content-addressed Storage
Atomic staging/commit, fsync, Account-UUID, SHA-256, Manifest/Sig, no-clobber, nameless object storage, disk reserve, Reconcile. Abnahme: Bytegleichheit, corrupted existing blob erkannt, ENOSPC/kill -9/renamed .part, orphan detection, keine Löschung und keine ungültige committed Version.

### IBS-009 — Secret Vault
AEAD, key rotation/recovery/key IDs, tmpfs-Provider-Verzeichnisse, Redaction/Secret-Canaries, Account-Isolation, Consent für Passwortspeicherung, TTL-MFA. Abnahme: keine Secrets in Volume, Logs, argv/env oder API; Restart-Recovery, falscher Key/Account verweigert; Account disconnect widerruft lokale Sessions ohne Archive zu löschen.

### IBS-010 — Photos-Provider
Inventory und Varianten, stabile Account/Library/Asset-ID, Alben/Ordner, Live- & RAW-Pairing, Original/Varianten ohne Reencode, sichere Requests, provider-specific pagination. Abnahme: jede erreichbare erwartete Testressource mit lokalem Hash und Role, keine stillen Lücken oder Remote-Mutation, Capability-Report.

### IBS-011 — Metadata Engine
Raw redigiert, normalized JSON, XMP, ExifTool read-only, Opaque-Binärwerte, Versionshash, getrennte eingebettete/Apple-Provenanz. Parser-Ressourcenlimits. Abnahme: Unicode/GPS/Timezone/Unknown/keyword/title, kaputte Plists und XMP-Orientation, Live-MOV-Sidecar, metadata-only change, XMP/Raw roundtrip. Fehlende/exkludierte Werte klar im Coverage-Bericht.

### IBS-012 — Drive-Provider
Remote-Inventory und vollständige Parent-/Child-Graphen, IDs/ETags/Raw, sichere Namensbehandlung, Stream/Retry, eigenständige History. Abnahme: verschachtelte und leere Ordner, Pfad-/Unicode-Kollisionen, ID-Rename, geänderte Bytes gleicher Größe, Remote-Delete ohne Blobverlust, keine Mutationen. Zugriffseinschränkungen melden.

### IBS-013 — Scheduler / Reconciliation
Jobs und Retry-After/Jitter/circuit breaker, Pause/Resume, Workload-Limits, konsistente Inventurscopes, vollständige/partielle Snapshot-Status, zwei Inventuren für tombstone. Abnahme: 429/503/401/ADP, unvollständiges Listing, DST, erneuter Worker, idempotent resume, keine irrtümliche Löschung und unabhängige Accounts.

### IBS-014 — API / Access Control
OpenAPI, lokales Admin-Login, CSRF/Secure Session, RBAC/Account-Scopes, pagination, SSE, idempotency, sanitized audit. Abnahme: negative direkte Objekt-IDs, Rollenmatrix, login brute-force/throttle, keine generische Remote-Execution. Secrets nie serialisieren.

### IBS-015 — WebUI
Dashboard Photos/Drive/Metadata/Integrity; Account Wizard, MFA/ADP/Pause, Jobübersicht, Katalog/Capabilities, Restore-Wizard. Zugängliche, responsive UI, klarer Teilbackup-Status. Abnahme: Playwright mit zwei Accounts; geänderte/gelöschte Items sichtbar; Reauth-Status bedienbar; kein ungesicherter Secret-Cache; keine unechten Fortschrittswerte.

### IBS-016 — Restore und Offline Recovery
Lokal-Export anhand manifestierter Pfade und Blob-Refs, historischer Stand, XMP+JSON+Pairing, Zeitfelder, Namensmapping, Signaturvalidierung; rebuild catalogue aus Manifests. Abnahme: frische DB/anderer Host, komplette Testbibliothek inkl. älterer Version mit SHA-256 identisch, fehlende/kaputte Blobs gemeldet, kein Apple-Login erforderlich.

### IBS-017 — Docker und Betrieb
Compose für amd64/arm64, nonroot, internal DB, minimal mount permissions, Secrets, no socket, readiness, Ressourcenlimits; lokaler TLS-Proxy mit selbstsigniertem Zertifikat (Spezifikation §10), NAS-Permissions-Runbook, sichere Offsite-Sicherung, SMTP-/Webhook-Alerts. Abnahme: frische Installationen, restart/upgrade/rollback, DB nicht öffentlich, GUI nur per HTTPS, Zertifikat mit passenden SANs, Schlüssel nicht im Image, NTP/DST, Offsite Restore-Test. Reales NAS erst nach Zielbestätigung prüfen.

### IBS-018 — Release-/Security-Gate
Synthetic load 100k Assets/10k Drive-Dateien, Live-E2E nur opt-in, fuzz/negative tests für path traversal/SSRF/XXE, coverage aller Provider-Capabilities, SBOM, SCA, SAST, Trivy, signierte Digests, dokumentierter Security Review und Restore-Drill. Abnahme: sämtliche P1-Kriterien mit Evidence, keine offenen Blocker, klare Limits von ADP/FIDO/Apple-Metadaten; Maintainer-Freigabe vor Veröffentlichung. Kein pauschales „100% iCloud gesichert“.

### IBS-019 — Wartbarkeit
Versionen gepinnt, Upstream-Release-Monitor, Patch-Rebase in Testbranch, Contract-/Restore-Regression, Changelog, Backout. Abnahme: reproduzierbarer Update-Dry-Run mit dokumentierter Rollback-Prozedur und aktualisierter License/SBOM.

### IBS-020 — Optionale Erweiterungen
Gemeinsame sichere Auth nur nach Nachweis; optionale rclone-Photos-Crosschecks; OIDC, verschlüsselte Remote-Replikation, granularere Alben-/Drive-Restores, Retention-GC mit Dry Run/Bestätigung. Je Feature eigener ADR/Threat Model. Kein Scope-Creep im MVP.

## Erweiterter Umfang (ADR-0002)
Ohne Abhängigkeit zu IBS-006, damit Photos/Drive nicht auf unsichere Bereiche warten. Vor Umsetzung Threat Model ergänzen. „Nicht machbar“ mit Beleg ist ein gültiges Spike-Ergebnis. IBS-018 setzt diese Pakete mit voraus.

### IBS-021 — Spike Mail/Kalender/Kontakte
Priorität P0, Größe M, Abhängigkeiten: 002. IMAP, CalDAV, CardDAV: Serveradressen, Vollständigkeit, IDs, Änderungen, geteilte Kalender, Drosselung. Abnahme: Evidence-Matrix und Read-only-Negativtest.

### IBS-022 — Spike Notizen/Erinnerungen/weitere Daten
Priorität P0, Größe L, Abhängigkeiten: 002, 003. Web-Schnittstelle, Gerätebackup und Apple-Datenexport je Bereich aus Spezifikation §1a prüfen. Abnahme: je Bereich belegter Weg oder dokumentiert „nicht machbar“.

### IBS-023 — Spike lokales iPhone-/iPad-Backup
Priorität P0, Größe L, Abhängigkeiten: 002. libimobiledevice: USB-Kopplung, WLAN, aktuelles iOS, Inkrement-Verhalten, Verschlüsselung, Container ohne Privilegien, enthaltene Datenbereiche. Abnahme: Testgerät-Evidenz oder „blocked“.

### IBS-024 — Provider Mail/Kalender/Kontakte
Priorität P1, Größe L, Abhängigkeiten: 008, 009, 021. Nur lesender Adapter, Originale .eml/.ics/.vcf, Versionierung, Export. Abnahme: Restore bytegleich, keine Remote-Mutation.

### IBS-025 — Provider Notizen/Erinnerungen und Datenexport-Import
Priorität P1, Größe L, Abhängigkeiten: 008, 009, 022. Nur belegte Wege umsetzen; Apple-Datenexport als Import. Abnahme: Coverage-Bericht mit Lücken.

### IBS-026 — Lokales Gerätebackup
Priorität P1, Größe L, Abhängigkeiten: 008, 009, 023. Isolierter Worker, Arbeitskopie und Snapshot-Übernahme. Entscheidung zur Verschlüsselung vorab. Abnahme: Wiederherstellung auf Testgerät.

### IBS-027 — Vorschau und Medienwiedergabe
Priorität P1, Größe L, Abhängigkeiten: 008, 009, 010, 014. Isolierter Vorschaudienst, verschlüsselte Thumbnails/Derivate, Galerie-Endpunkte, Video mit Range. Abnahme: Bilder und Videos (HEIC, RAW, HEVC, Live) ansehbar, Originale unverändert, kein Klartext auf Datenträgern, Cross-Account-Negativtest, Konverter-Lizenz geprüft.

### IBS-028 — Google Drive
Priorität P1, Größe L, Abhängigkeiten: 008, 009, 014. Nur lesender Anschluss (ADR-0005). Abnahme: Test mit separatem Google-Konto (Listing, Änderungen, Export, Token-Ablauf), Restore bytegleich, Read-only-Negativtest, Egress im Container geprüft.

## Ergänzungen durch ADR-0003 (Verschlüsselung)
IBS-006: Kryptoformat und Schlüsselmodell. IBS-008: verschlüsselte Ablage, HMAC-Namen, Ciphertext-Hash. IBS-009: Account-Schlüssel, Recovery-Key, iOS-Backup-Passwort. IBS-015: Archiv-Browser und „Jetzt prüfen“. IBS-016: Restore auf frischem Host nur mit Recovery-Material. IBS-017: verschlüsseltes DB-Volume, Schlüssel-Mount. IBS-026: verschlüsseltes iOS-Backup.

## Meilensteine und Go/No-Go
- M0 — Discovery: IBS-001–006. Machbarkeit belegt oder explizit blockiert. Kein Produktivzugriff.
- M1 — CLI/Core: IBS-007–013. Vollständiges lokales Backup der sichtbaren Testdaten, verifiziert/versioniert; keine UI-Abhängigkeit.
- M2 — Bedienung/Restore: IBS-014–017. Multi-Account-Webdienst und reproduzierbarer Restore.
- M3 — Freigabe: IBS-018. Security-/Recovery-Gate vor produktivem Betrieb.
- M4 — Wartung: IBS-019–020. Keine zwingenden optionalen Features für 1.0.

Empfohlener Start: IBS-001/002 nach Repo-Entscheidung, anschließend Auth-Spike und die beiden Provider-Spikes; dadurch werden wesentliche Risiken vor UI-Entwicklung geklärt. Verantwortlichkeiten können später zugewiesen werden; noch keine GitHub-Issues eröffnet.
