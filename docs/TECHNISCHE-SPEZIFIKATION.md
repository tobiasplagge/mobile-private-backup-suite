# Technische Spezifikation — Mobile Private Backup Suite
**Version:** 0.1 · 25.12.2026 · Architekturentwurf, nicht implementiert  
**Zielplattform:** Linux / Synology Container Manager (amd64, arm64); NAS-Modell/DSM-Support noch prüfen.

## 1. Produktziel, Umfang und Definition von Vollständigkeit
Ein zentraler, selbst gehosteter Backupdienst für mehrere eigene Apple-Accounts. Sicherung aller erreichbaren Daten außer Passwörtern (Abschnitt 1a) ohne Cloud-Daten zu verändern. Wiederherstellung einzelner Dateien, vollständiger Album-/Ordneransichten und historischer Sicherungsstände ohne Apple-Verbindung. Jede verfügbare fachliche Information wird entweder gesichert, als nicht zugänglich, nicht unterstützt, fehlend oder fehlerhaft ausgewiesen. Technisch nicht zugängliche Informationen können nicht rekonstruiert werden. Keine Zusage, eine gesamte Apple-Fotomediathek inklusive Faces/Memories unverändert zurückzuimportieren.

Nicht im Umfang: Passwörter und Schlüsselbund. Nicht im MVP: automatische Cloud-Restores, öffentliche SaaS/Multi-Tenant-Installation. Nur autorisierte Accounts, lokale Administrationsoberfläche.

## 1a. Datenbereiche und Zugriffswege
Ziel ist alles außer Passwörtern (ADR-0002). Ein Ziel ist keine Zusage: Ein Bereich gilt erst nach belegtem Spike als unterstützt, sonst erscheint er in UI und Bericht als not_exposed oder unsupported.

| Bereich | Weg | Stand | Paket |
|---|---|---|---|
| Fotos, Videos, Drive | inoffizielle Web-Schnittstellen (§5, §6) | Spike offen | 004, 005 |
| Mail | IMAP mit app-spezifischem Passwort | von Apple dokumentiert | 021, 024 |
| Kalender, Kontakte | CalDAV/CardDAV mit app-spezifischem Passwort | Zugriff von Apple dokumentiert; Serveradressen und Verhalten testen | 021, 024 |
| Notizen, Erinnerungen | kein offizieller Massenexport gefunden; aktualisierte Erinnerungslisten nicht per CalDAV | unsicher: Web-Schnittstelle, Gerätebackup oder manueller Apple-Datenexport als Import | 022, 025 |
| iCloud-Gerätebackup | nur proprietäres Werkzeug bekannt (Herstellerangabe) | kein direkter Download geplant | - |
| Ersatz: lokales iPhone-/iPad-Backup auf das NAS | libimobiledevice, Kopplung per USB, danach WLAN | unsicher: WLAN mit aktuellem iOS und Container ohne Privilegien testen | 023, 026 |
| Nachrichten, Health, Safari, Sprachmemos, Freeform, sonstige App-Daten | ggf. über Gerätebackup oder Apple-Datenexport | ungeklärt, je Bereich einzeln nachweisen | 022, 023 |
| Google Drive (ADR-0005) | offizielle Drive-API, `drive.readonly` | umgesetzt, nur gegen Simulation getestet | 028 |
| Passwörter, Schlüsselbund | - | ausgeschlossen | - |

Regeln für die neuen Bereiche:
- IMAP nur mit EXAMINE und BODY.PEEK (Mails nicht als gelesen markieren); kein STORE, APPEND, COPY, MOVE, EXPUNGE und kein SMTP. CalDAV/CardDAV nur OPTIONS, PROPFIND, REPORT, GET. Negativtests wie in §3, denn app-spezifische Passwörter erlauben auch Schreiben.
- Originale (.eml, .ics, .vcf, Backup-Dateien) bleiben byte-identisch.
- Gerätebackup: verschlüsselte Backups enthalten Health-Daten, aber auch gespeicherte Passwörter; unverschlüsselte enthalten kein Health. Entschieden: verschlüsseltes Backup. Das iOS-Backup-Passwort liegt im Vault und gehört zum Recovery-Material. In der GUI nur freigegebene Bereiche per Allowlist lesen (Machbarkeit: IBS-023), Schlüsselbund immer gesperrt; bis dahin nur Gerät, Datum, Größe und Prüfstatus.
- Ändert das Backup-Werkzeug sein Verzeichnis inkrementell, arbeitet es auf einer Arbeitskopie; jeder abgeschlossene Lauf wird als unveränderlicher Snapshot übernommen.
- Kein privilegierter Container ohne eigenes ADR (§10).

## 2. Architekturentscheidungen
- **Own suite, not a deep fork.** Python 3 (unterstützte Upstream-Version im Spike), FastAPI / Pydantic, SQLAlchemy + Alembic; PostgreSQL (unterstützter Major, im Lockfile festlegen); React + TypeScript; Go Drive-Reader mit bewusst kleinem Interface. ExifTool isoliert, versionsgepinnt. Kein Redis im MVP: persistente Postgres-Jobqueue über SKIP LOCKED/Leases und Heartbeats.
- Photos-Provider nutzt icloudpd/pyicloud_ipd für Auth, Library-/Variant-/Asset-Lesen. Kleinste nötige Patches als reproduzierbarer Patchset; upstream-priorisiert. Drive-Provider nutzt rclone zuerst als Read-only-CLI-PoC, dann typisierten Go-Reader um das API-Paket für Raw-/ETag-Daten. Alternative rclone Photos nur Crosscheck/optionaler Fallback, nicht unbemerkt mischen.
- Web/API ohne Apple-Sessiondateien und ohne Schreibrechte auf das Archiv. Auth/Provider-Worker schreiben nur per vorgesehenem Ingest. Separate Restore-Komponente liest Archiv; übersichtliche lokale Exporte. Katalog ist abgeleitet rekonstruierbar, nicht einzige Wahrheitsquelle.
- Kein Docker-Socket, Host-PID oder privilegierter Container. Adminkonto getrennt von Apple-Accounts. Kein Internet-Exponieren standardmäßig.

```mermaid
flowchart TD
 B[Browser / lokaler Reverse Proxy] --> A[FastAPI + RBAC]
 A --> D[(PostgreSQL: Jobs / Katalog)]
 D --> W[Scheduler + Worker]
 W --> P[Photos Adapter: icloudpd]
 W --> R[Drive Adapter: rclone/Go]
 P --> C[Apple iCloud Photos]
 R --> E[Apple iCloud Drive]
 W --> V[Secret Vault: account scoped]
 W --> I[Ingest: staging / SHA-256 / verify]
 I --> S[(NAS: immutable blobs / signed manifests)]
 A --> T[Restore / Suchindex]
 T --> S
 S --> H[Separate Snapshot / offsite Kopie]
```

## 3. Provider-Vertrag
Versionierte JSON-Schemas mit klaren Capabilities. Provider-Fehler per typed result, keine Rückgabe von Zugangsdaten:
```text
capabilities(account) -> {scope, supports, limitations, provider_version}
begin_auth(account) -> challenge | ready
submit_challenge(account, challenge_id, response) -> ready | next_challenge
probe_session(account) -> state
list_roots(account) -> roots
list_page(account, root, continuation) -> {items, memberships, cursor, complete}
get_record(account, root, remote_id) -> fachlicher Rohrecord + NormalizedRecord
list_resources(account, remote_id) -> [{role, variant_id, mime, size, remote_revision, checksum?}]
open_resource(account, resource_id, expected_revision, offset) -> stream + response_info
```
Read-only ist ein fachlicher Vertrag, keine HTTP-Methoden-Whitelist: Apple nutzt auch POST für Lesefunktionen/Auth. Mutation verboten. Provider-Datei- und Prozesszugriff strikt je Account; keine frei wählbare URL/Command in der API. Test mit Spy-Transport, der unbekannte Endpunkte und semantische Mutationen blockiert. Provider-Sessions voneinander entkoppeln; Apple-Account-Verbindung im UI führt beide Auth-Flows kontrolliert zusammen.

## 4. Authentifizierung und Multi-Account
Zustand je Provider und Account: UNCONFIGURED → AUTHENTICATING → MFA_REQUIRED / ADP_APPROVAL_REQUIRED / SECURITY_KEY_REQUIRED → READY; bei Problemen REAUTH_REQUIRED, THROTTLED, BLOCKED, ERROR. Ablauf bei Reauth: pausieren, Benachrichtigung, laufende sichere Staging-Datei erhalten, nach erfolgreichem erneuten Probe weiter.
- Web-Wizard über HTTPS oder lokalem Loopback: Apple-ID, Passwort, MFA-Code nur im Request-Body; ID maskiert. Admin re-auth vor Anlegen von Credentials. Kurzlebige Challenge-ID, TTL <= 5 min (ADP-Wartefenster providerabhängig), gebunden an Account und Administrator-Session, Rate Limit.
- Passwort nur transient; wenn Upstream bei Session-Erneuerung Passwort benötigt, separat explizite Option zur verschlüsselten Speicherung. Ohne Opt-in erneute Eingabe. MFA nie persistieren. FIDO ggf. lokaler unterstützter Flow; keine simulierte Hardware-Key-Funktion.
- Persistente Cookie-/Trust-/PCS-Daten verschlüsselt via standardisierte AEAD (z.B. AES-256-GCM, Unique nonce, AAD Account+Provider+Schema), Master-Key getrennt vom DB-/Backup-Volume als gemountetes Secret mit minimalen Rechten; Rotation, Recovery-Key offline und Key-ID. Laufzeitdateien nur account-spezifisch im tmpfs 0700, Datei 0600, atomic encrypted writeback, keine Klartext-Volumes. Falls rclone-Konfigurationsverschlüsselung genutzt, Schlüssel über geschützten Credential-Helper; obscure allein verboten.
- ADP-Webzugriff ist bewusste Benutzerentscheidung: keine erzwungene Deaktivierung, Apple-Gerätebestätigung respektieren. Bei nicht unterstützter Konfiguration klarer Status statt Endlosschleife.
- Model: admin (Konten/Jobs/Policies), operator (zugewiesene Accounts, Backup starten), viewer (zugewiesener Katalog), restore (zugewiesene Accounts, Export). OIDC optional später; lokales Adminpasswort Argon2id und optional TOTP/WebAuthn. Secure HttpOnly SameSite-Cookies, CSRF, Login-Throttling, Session-Rotation bei Rechteänderung. Nutzer dürfen nur eigene/zugewiesene Accounts adressieren; jede Objekt-ID über Account prüfen.
- App-spezifisches Passwort (Mail, Kalender, Kontakte): für unbeaufsichtigte Läufe nur mit ausdrücklichem Opt-in verschlüsselt im Vault; nie in Logs oder Argumenten. Eine Änderung des Apple-Passworts widerruft es: Status REAUTH_REQUIRED.

## 5. Photos / Metadaten
| Kategorie | MVP/Release-Regel | Nachweis |
|---|---|---|
| Originaldatei jedes Fotos/Videos (HEIC, JPEG, RAW, ProRAW, MOV, MP4 u.a.) | Byte-identisch archivieren, Prüfsummen | Stream + SHA-256; kein Rewrite |
| Live Photos | Still + Video, Rollen und ID-Verknüpfungen, ggf. editierte Ressourcen | Asset-ID, Pairing-ID aus Datei falls vorhanden |
| RAW+JPEG / Original-Alternativen | alle angebotenen Komponenten | Variantenliste + Blob-Refs |
| Rendered edits | angebotene adjusted-Ressourcen separat versionieren | niemals vollständige Edit-Historie behaupten |
| Kleinere Varianten/Thumbnails | alle exponierten unterschiedlichen Ressourcen standardmäßig, optional bewusst abwählen | Report inkl. Policy/Bytes |
| EXIF, IPTC, XMP, QuickTime/HEIF, ICC, Hersteller/MakerNotes | Original enthält eingebettete Bytes; zusätzlicher ExifTool-JSON-Export (read-only, Gruppen und Duplikate erhalten, z.B. -G1:4 -a -u -s -n -j nach getesteter Tag-Konfiguration) | Extraktionsstatus je Ressource, unknown tags nicht still verwerfen |
| GPS/Datum/Zeitzone/Kamera | eingebettete und Cloud-Werte getrennt; Offset unbekannt bleibt null | Provenance, Originalwert, Normalisierung |
| Titel/Caption, Beschreibung, Keywords, Favorit, Hidden, Deleted | JSON-Raw + normalisiert + interoperables XMP soweit abbildbar | Versionierung bei Metadata-only-Änderung |
| Library, Alben, Ordner, Membership, Sortierung, Shared Library | separate Graph-Strukturen, nur sichtbare Zugehörigkeiten | stabile IDs pro Zone, Tests zu verschachtelten Ordnern |
| Bearbeitungsdaten (Plist/CRDT/opaque), Gesicht/Personen, Tiefen-/Portrait-/Motion-Daten, Shared Albums, Memories | sichern sobald sichtbar; opaque original erhalten; nicht zugängliche klar kennzeichnen | Capability-Test, kein Vollständigkeitsversprechen |
| Recently Deleted | soweit lesbar separat erfassen; kein Löschen, optional ausdrücklich einschließen | Flag, Zugriffs-/Vollständigkeitsstatus |

Raw-Record-Schema: provider_version, account_uuid, library_id, stable_id, record_type, observed_at, field_values (ursprüngliche Datentypen/opaque Base64), field_status, remote_revision, redactions [{json_pointer, reason}], source_record_hash (über redigierte kanonische Daten). Redaktion nur transport-/authbezogen: URLs/Token/Session-Headers entfernen, fachliche binäre Daten unverändert erhalten. Decoder erzeugt zusätzliche Felder statt Rohwerte zu überschreiben; fehlende Werte und nicht interpretierbare Payloads unterscheiden. Kein globaler Raw-HTTP-Dump. Bei Label-/Metadatenänderung neuer Metadaten-Blob auch ohne neuen Medienhash.

Metadatenabdeckung: pro Feld/Resource/Library status=present|absent|not_exposed|unsupported|error|redacted_secret, in UI und maschinenlesbarem Bericht; present zählt nur dauerhaft gesicherte und validierte Daten. Keine 100%-Aussage für nicht messbare Apple-Interna.

## 6. iCloud Drive
Rekursive vollständige Inventur inklusive leerer Verzeichnisse und aller vom Webservice sichtbaren Wurzeln. Pro Node: provider ID (drivewsid/docwsid/itemid/zone, Verlässlichkeit testen), parent ID, roher Name, relativer Pfad, Dateityp, size, created/modified/changed, ETag/remote revision, verfügbare fachliche Zusatzfelder, Zugriffstatus. Raw JSON und Normalform erhalten. Ob Dateipakete, App-Container, geteilte Ordner, macOS-Ressourcenforks/xattrs vollständig exponiert sind, mit Testdaten prüfen. Historische Drive-Versionen *ab Erstbackup*, nicht rückwirkend ohne explizite Quelle.
Erkennen: Rename anhand stabiler ID (wenn nicht stabil: Delete-/New-Beobachtung ohne automatische Löschung); gleiche ID neuer ETag oder anderes Size/mtime → neue Version. Wenn ETag fehlt/unklar, erneutes Hashen periodisch und bei jedem unsicheren Vergleich; gleiche Zeit und Größe beweisen keine gleichen Daten. Wiederherstellungspfade aus Manifest, nicht aus ungeprüftem Remote-Pfad. Unicode-Normalisierung nur für sichere Exportnamen; Rohname unverändert im Katalog.

## 7. Storage, Versionsmodell und Crash-Konsistenz
```
/backup/accounts/<account-uuid>/
  blobs/hmac/<prefix>/<hmac>          # verschlüsselt
  manifests/<snapshot-id>/manifest.json
  manifests/<snapshot-id>/manifest.sig
  staging/<job-id>/<random-id>.part
  exports/<restore-job-id>/photos/...
  exports/<restore-job-id>/drive/...
```
Alle Ablagen sind verschlüsselt (ADR-0003); „byte-identisch“ meint den entschlüsselten Inhalt. Objektnamen sind HMACs mit Account-Schlüssel, nicht der Klartext-Hash; Deduplizierung nur innerhalb eines Accounts. Originale unveränderliche Content-Addressed Storage-Objekte pro Account. Dateiname, Pfade, Zeiten, Album-Versionen und Metadata-Sidecars als Manifest/Blobs. Exporte in lesbarer Ordnerstruktur inkl. Originaldateinamen und Sidecars; Kollisionen deterministisch mit stabiler ID auflösen, Mapping exportieren. Kein Zwang zur doppelten Speicherung sämtlicher Medien in einer separaten Browse-Ansicht. Kein Hardlink in editierbare Exportpfade. Blob-Namen ausschließlich interne HMAC-Hexstrings.

DB: accounts, provider_sessions (encrypted refs), capabilities, principals, grants, jobs, job_items, inventory_runs, remote_items (account,provider,library,stable_id unique), observations, asset_versions, resource_refs, blobs (account,sha256,size), album_edges, snapshots, snapshot_entries, audit_events. Unique Constraints, FK Account-Grenzen, idempotency_key für Jobstarts, DB-Fencing-Token für Lease-Verlust. Versionen verweisen auf *sämtliche* benötigte Medien/Metadata-Blobs. Manifests schema_version, account, provider_versions, scan_interval, roots, expected/seen/errors, item/member/version references, completeness, prev_snapshot, signing_key_id. Hash und Signatur (Ed25519, separater Key, Public Key offline) auf kanonischen Bytes; kein Apple-Passwort darin.

Ingest-Protokoll:
1. Manifest-/Job-ID und erwartete Ressourcen festlegen, paginiert enumerieren; Listing-Fehler explizit erfassen.
2. Stream in exklusiv erstellte .part (kein Symlink), SHA-256 und Bytecount über den Klartext, Ablage nur verschlüsselt (kein Klartext-.part); bei neuem Remote-Revision restart, bei Range-Responses Offset/Gesamtlänge prüfen. Größe mit Quelle vergleichen, Apple-Checksumme nur bei verifiziertem Algorithmus. Download aus sicher validierten HTTPS-Destinationen; keine beliebigen Redirects/privaten Netze.
3. fsync Datei, atomare Finalisierung im selben Filesystem ohne Überschreiben eines vorhandenen Blobs; vorhandenen Blob verifizieren; fsync Verzeichnis. Keine Referenz auf unbestätigten Blob.
4. Metadaten/Manifest schreiben, signieren und atomar committen; DB als Katalog aktualisieren. Durable Manifest ist Commitmarker; Startup-Reconciliation importiert fehlende DB-Einträge oder quarantänisiert DB-Referenzen ohne gültiges Manifest. Crash-Orphans nicht automatisch löschen.
5. Scan erst COMMITTED_COMPLETE, wenn alle erwarteten Einträge und benötigte Ressourcen gesichert oder ausdrücklich Policy-ausgeschlossen sind. Fehlerstatus COMMITTED_PARTIAL trägt Scope und fehlende Objekte; letzter guter kompletter Stand bleibt erhalten. Cloud ist keine transaktionale Point-in-Time-Quelle; Snapshot enthält Scanbeginn/-ende und Konsistenzhinweise. Erneute Verifikation bei sich ändernden Objekten.

Entfernte Elemente: erst bei nachweislich vollständigem Listing (ohne Filter-/Scope-/Permission-Änderung), bestätigt in zwei vollständigen Inventuren, markieren; sonst unknown. Kein physisches Entfernen. Standard keine automatische Löschung, keine GC. Spätere Retention nach separatem ADR, Dry Run, Bestätigung, Offline-Backup und Referenz-/Legal-hold-Prüfung. NAS-Snapshots nur bei vorhandener Unterstützung; mindestens zweite unabhängige verschlüsselte Kopie außerhalb dieses Servers, Restore regelmäßig testen.

## 8. Scheduler, Transfer und Überwachung
Default täglich 02:00 Europe/Berlin je Account, konfigurierbar; tägliche Jobs über UTC-Plan plus IANA TZ, DST dokumentiert (ein Lauf pro lokalem Tag). Erstimport ggf. tagelang. Initial 2 Transfers/Account, global 4 (anpassbar nach realen Tests). Adaptive Begrenzung bei 429/503, Retry-After respektieren, exponentieller Backoff mit Jitter, per Account circuit breaker, z.B. max. 6 Versuche pro Episode; MFA nicht wiederholt triggern. Fairness zwischen Accounts, Stop/Resume idempotent, kein erzwungener Abbruch fremder Jobs. Disk-headroom konfigurierbar, standardmäßig 10% + 2 GiB Mindestreserve (größere aktive Transfers separat reservieren); bei ENOSPC pausieren und nicht als erfolgreich melden.
Progress: Anzahl entdeckt / gesichert / fehlend, Bytes gesichert, Geschwindigkeit, geschätzte Zeit nur bei bekannter Gesamtmenge; initial „Inventur läuft“. Status je Datenbereich (§1a), Metadata und Integrity. Alerts: letzte erfolgreiche Sicherung je Dienst älter als 26 h, Reauth, partielle Inventur, Integritätsfehler, Platzmangel. SMTP/Webhooks optional, Secret-redacted, keine Dateinamen oder GPS in Nachricht. OpenTelemetry/Prometheus optional ohne account PII.

## 9. REST API / Weboberfläche
API v1 (JSON/OpenAPI, serverseitige RBAC, paginiert): GET/POST /accounts; POST /accounts/{id}/providers/{provider}/auth/start, /challenge, /disconnect; GET /accounts/{id}/capabilities; GET/POST /accounts/{id}/jobs; POST /jobs/{id}/pause|resume|cancel; GET /jobs/{id}, /events (SSE); GET /accounts/{id}/snapshots, /items, /versions; POST /accounts/{id}/restores; GET /restores/{id}; GET /health/ready (intern, keine Secrets). Account löschen trennt nur Auth/Planung, Archiv separat niemals still löschen. Kein generischer Execute-/Remote-Endpoint.
UI (deutsch/englisch erweiterbar; responsiv, barrierearm):
- Dashboard pro Account: letzte komplette Sicherung je Datenbereich, Alter, Delta, Grenzen, Speicher, aktiver Job, Reauth.
- Accounts: Wizard, MFA/ADP-Status, pausieren/trennen, Provider- und Capability-Matrix.
- Backup Jobs: Fortschritt, Stop/Resume, filterbare redigierte Fehler, Wiederholung.
- Archiv wie bei klassischen Backup-Lösungen: Auswahl von Sicherungsstand/Datum, Ordnerbaum, Alben, Suche, Versionshistorie, Vergleich zweier Stände, einzelner und mehrfacher Download, Restore. Raw/XMP/EXIF getrennt.
- Medien: Galerie, Vollbild, Videowiedergabe mit HTTP Range, Live Photos. Für im Browser nicht darstellbare Formate (HEIC, RAW, HEVC, ProRes) verschlüsselte Derivate; Originale bleiben unverändert. CPU-Last auf dem NAS messen. Mail/Dokumente: HTML bereinigen, keine externen Inhalte, nichts Aktives ausführen.
- Integrität: Aktion „Jetzt prüfen“ mit Bericht und Datum der letzten Prüfung.
- Entschlüsseln übernimmt ein eigener Lese-/Vorschaudienst ohne Internetzugriff, mit Account-Autorisierung; Klartext nur in RAM/tmpfs, Antworten mit Cache-Control: no-store. Exporte sind Klartext: Standard ist Browser-Download, Export aufs NAS nur nach deutlichem Hinweis.
- Hidden/gelöschte Fotos ohne Vorschaubild bis explizite Auswahl.
- Wiederherstellen: Snapshot auswählen, Datei-/Album-/Ordner-Export, Platzbedarf, manifestierte Pfadmappings und Verifikation.
- Settings: Zeitplan, Parallelität, Hinweis Speicherreserve, SMTP/Webhook, Backup- und Integritätsprüfung. Keine iCloud-Löschfunktion.

## 10. Deployment und Security by Design
Compose Services: api, web, db, scheduler/worker, isolated provider worker(s), isolierter Lese-/Restore-/Vorschaudienst (einziger lesender Dienst mit Archivschlüsseln außer dem Ingest; API erhält keine). Interne DB-/Job-Netze; nur Web-Gateway an localhost oder bewusst ausgewählte LAN-IP binden, TLS via lokalem Reverse Proxy. Die GUI ist ausschließlich per HTTPS erreichbar, standardmäßig mit selbstsigniertem Zertifikat: Erzeugung beim ersten Start mit SANs für konfigurierten NAS-Hostnamen und IP; privater Schlüssel in einem eigenen persistenten TLS-Volume, das nur der TLS-Proxy einbindet (Dateirechte 0600, getrennt von Master-Key und Provider-Secrets; nie in Image, Git oder Backup-Archiv); Fingerprint zur Prüfung anzeigen; dokumentierte Erneuerung; optional eigenes Zertifikat. HTTP leitet nur auf HTTPS um; kein HSTS beim selbstsignierten Zertifikat. WebAuthn kann ohne vertrauenswürdiges Zertifikat ausfallen, daher TOTP als zweiter Faktor. Die TLS-Verifikation ausgehender Verbindungen (Apple) bleibt davon unberührt und immer aktiv. Provider-Egress nur erforderliche Apple- und Google-Hosts (inkl. IMAP/DAV); Gerätebackup-Worker isoliert, nur mit nötigem LAN-/USB-Zugriff; dokumentierter Redirect-Validator (DNS-Rebinding/private ranges blocken); kein Netzwerk für reine Metadaten-/Preview-Parser. DB-Port nicht veröffentlichen; keine Telemetrie per Default. API nur read-only Archive-Mount oder Vermittler, kein Secret-Mount. Nicht-root, read_only root FS, tmpfs, no-new-privileges, cap_drop ALL, seccomp/AppArmor, Limits, Healthchecks. NAS UID/GID bei Installation. Mounts: archive, postgres-data, encrypted-provider-state, separate secrets, TLS-Volume (nur TLS-Proxy), staging auf demselben Volume wie blobs, exports begrenzt. Keine produktiven Secrets in .env/Compose YAML. Images nach Digest, amd64/arm64, signierte Releases und SBOM. Kein automatischer Update ohne Migration-/Restore-Tests; Backups vor Upgrade, Rollback-Plan. Bei NAS-Host-Kompromittierung können laufende Schlüssel/Backups betroffen sein; Sandbox alleine kein Schutz. Volume-Verschlüsselung/verschlüsselte Offsite-Kopie und separate Offline-Schlüssel als Betriebsanforderung.

| Bedrohung | Kontrolle / Test |
|---|---|
| Gestohlene Apple-Credentials / Trust-Tokens | Vault + getrennte Mounts, redacted logs, kein Password in argv/env, Revoke-Runbook; Secret-Canaries prüfen |
| Unautorisierter Zugriff / IDOR | Account-bound RBAC und Query-Scoping, direkte Objekt-ID-Negativtests für alle Endpunkte |
| Cloud-Mutation | Adapter-Methoden-Allowlist, Spy-Transport, keine generischen CLI-Parameter, read-only-Negativtest |
| Schadname / EXIF / ZIP | sichere Pfade, kein Symlink/Zip Slip, parser isolation, limit CPU/RAM/output, Fixture-Fuzzing |
| Teilbackup, Crash, Disk voll, Race | atomic writes, retries, lease fencing, kill -9/ENOSPC/Concurrent-tests |
| Manipuliertes Manifest / Ransomware | Hash/Signatur, immutable Policy, NAS-Snapshots/Offsite, Wiederherstellung mit offline Public Key |
| Supply chain | lockfiles, SBOM, CodeQL, Trivy/OSV, minimal permissions, Actions full SHA, attest/sign image |
| Apple API change/ADP denial | versionierte Contract-Fixtures, fail closed, Capability-Report, manueller Reauth |
| Datenexfiltration über Logs/Benachrichtigung | Allowlist-Logging, kein GPS/Namen/Tokens, Tests; Zugriff auf lokale Logs |
| Webangriffe | CSP, keine Fremdskripte, CSRF, HTTPS, rate limit, escaped render, audit Events |

Security Gate: keine offenen kritischen/hohen ausnutzbaren Findings ohne dokumentierte befristete Maintainer-Freigabe; Release-Builds nur aus reviewed main. Software nicht als vollständig sicher oder Apple-offiziell bewerben.

## 11. Restore und Abnahmekriterien
Restore lokal, ohne Apple-Zugriff: Auswahl Snapshot/Asset/Album/Drive-Pfad, sichere Exportnamen, Originalbytes und Sidecars/JSON/Manifest kopieren, Dateizeiten soweit OS unterstützt setzen (sonst im Manifest). Live-/RAW-Paare und Membership im Export enthalten; keine automatische Cloud-Einspeisung. Verify über Blob-Hash, Manifest-Signatur, Count/Size, fehlende/inkonsistente Daten melden. Bei verlorenem PostgreSQL aus gültigen Manifests neu aufbauen. Restore auf frischem NAS mit separatem Key/Exportmedium testen. RPO-Ziel 24 h bei erreichbarer Quelle und READY-Auth; RTO abhängig von Datenumfang und I/O, Pilot-Benchmark statt Garantie.
MVP-Abnahme: zwei isolierte Testaccounts, Original/RAW/Live/Video + Drive-Nested/Empty Folder und Unicode-Kollisionen; Metadaten-only-Update; Inhalt mit identischem Namen/Größe; Rename/Remote-Delete; Netzwerkabbruch, 429, 503, MFA, ADP; Disk voll; Prozessabbruch vor/nach Manifest; DB-Rebuild; Cross-Account-Verweigerung; Restore aller ausgewählten Versionen mit identischem SHA-256. Testkonto mit ADP und ohne ADP, ggf. FIDO separat. 100k-Asset/10k-File synthetischer Katalog-Test mit begrenztem RAM; Performancewerte dokumentieren. Alle nicht erreichbaren Kategorien explizit sichtbar. Keine Produktionsdaten vor erfolgreichem Gate.
Für jeden weiteren unterstützten Bereich aus §1a: Sicherung, Offline-Restore bzw. Export und Read-only-Negativtest.

## 12. Offene Entscheidungen
Gerätebackup: verschlüsselt (entschieden). Backups starten immer automatisch, keine Passphrase (entschieden, ADR-0003). Verschlüsseltes DB-Volume auf dem Ziel-NAS.
Öffentliches Repo (bestätigt), Suite-Lizenz, Ziel-NAS (CPU, DSM, Filesystem, Speicher), FIDO-Support, reale Apple-Quoten, Backup-Frequenz/Retention, benötigte Shared Albums/Drive-Pakete, Key-Recovery-Modell (Host-Secret vs externes KMS), Verschlüsselungs-/Offsite-Ziel und tatsächliche Restore-Performance. Erst nach Spike entscheiden, ob Go-API-Patch nötig und ob gemeinsame Sitzung technisch sicher möglich ist. Baselines und Quellen siehe UPSTREAM-ANALYSE.md.
