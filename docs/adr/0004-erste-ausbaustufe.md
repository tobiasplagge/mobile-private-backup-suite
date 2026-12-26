# ADR-0004: Erste Ausbaustufe ohne Apple-Verbindung
Status: proposed
Datum / Owner / Review: 25.12.2026 / project-lead / Security-Review offen
Kontext und Anforderungen: Der Maintainer hat den Start der Umsetzung angewiesen und die Upstream-Prüfung (IBS-002) vorerst zurückgestellt. Backups sollen immer automatisch starten.
Entscheidung: Zuerst der Kern (Verschlüsselung, unveränderlicher Speicher, Zeitplan, HTTPS-GUI, Restore) mit einem nur lesenden Import-Ordner als erster Quelle.
Abweichungen von der Spezifikation:
- Kein PostgreSQL und kein Alembic: Katalog wird aus den verschlüsselten Manifesten gelesen; Benutzer, Konten und letzter Jobstatus liegen in einer verschlüsselten Zustandsdatei. Damit keine Dateinamen im Klartext auf dem Datenträger.
- Zwei Prozesse: `web` (TLS, GUI, Weiterleitung; keine Schlüssel) und `core` (API, Anmeldung, Jobs, Entschlüsselung). Noch kein separater Lese-/Vorschaudienst; der Bilddecoder läuft als eigener Kurzzeitprozess, aber im selben Container.
- Manifeste sind per AES-GCM authentifiziert, noch nicht zusätzlich mit Ed25519 signiert.
- Manifeste haben noch keine Verkettung (`prev_snapshot`); „Jetzt prüfen“ bemerkt einen vollständig gelöschten Sicherungsstand nicht.
- Sitzungen liegen im Speicher. Kein TOTP, kein Jobabbruch/Pause, keine Lease (ein Prozess, ein Worker).
- Verschlüsselungsformat: siehe apps/worker/ibs_core/crypto.py (HKDF je Blob, AES-256-GCM in 1-MiB-Blöcken, X25519 für Recovery).
Sicherheits-, Lizenz-, Datenschutz- und Betriebsfolgen: Eigenes STREAM-Format auf etablierten Primitiven braucht unabhängigen Review vor echten Daten. HEIC über pi-heif (nur Dekoder, LGPL-Bibliotheken) auf Python 3.14 statt pillow-heif mit GPL-Encoder (26.12.2026, vom Maintainer bestätigt); Lizenz MIT. Jeder Lauf liest alle Quelldateien und vorhandenen Blobs vollständig (unveränderte Inhalte werden nicht neu geschrieben); Laufzeit auf dem NAS messen.
Tests / Migration / Rollback: pytest, tests/e2e_ui.py. Container, Compose und NAS-Betrieb ungetestet.
Offene Einschränkungen: keine Video-Umwandlung, keine Apple-Provider, keine Benachrichtigungen, keine Speicherplatzreserve, keine CI.
