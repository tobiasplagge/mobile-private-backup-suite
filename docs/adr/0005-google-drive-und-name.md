# ADR-0005: Google Drive als Quelle und neuer Projektname
Status: proposed
Datum / Owner / Review: 26.12.2026 / project-lead / Security-Review offen
Kontext und Anforderungen: Der Maintainer will zusätzlich Google Drive sichern und das Projekt „Mobile Private Backup Suite“ nennen.
Optionen / Quellen: rclone als Unterprozess (weitere Binärabhängigkeit, Token in Konfigurationsdatei) oder eigener kleiner Leser mit httpx (gewählt). https://developers.google.com/identity/protocols/oauth2 , https://developers.google.com/identity/protocols/oauth2/native-app , https://developers.google.com/workspace/drive/api/reference/rest/v3/files (gelesen 26.12.2026)
Entscheidung:
- Anzeigename „Mobile Private Backup Suite“, Kurzname `mobile-private-backup-suite`. Interne Kennungen bleiben (`IBS-`, `ibs_*`, `IBS_*`, Kryptoformat), damit Daten lesbar bleiben.
- Nur Scope `drive.readonly`; nur GET auf feste Drive-Pfade plus POST an den Token-Endpunkt; keine Weiterleitungen.
- Anmeldung mit eigenem OAuth-Client „Desktop-App“, PKCE S256 und `state`; der Nutzer kopiert die Adresse `http://127.0.0.1:53682/?code=…` in die GUI.
- Client-Secret und Refresh-Token liegen getrennt vom Kontodatensatz in der verschlüsselten Zustandsdatei.
- Umfang: „Meine Ablage“ samt Papierkorb. Docs, Tabellen, Präsentationen und Zeichnungen als DOCX, XLSX, PPTX, PNG (keine Originale, Export max. 10 MB). Geteilte Inhalte, geteilte Ablagen und nicht exportierbare Typen werden je Sicherungsstand aufgelistet.
- Netz: `core` bleibt ohne Internetzugang; ein `egress`-Prozess erlaubt nur CONNECT zu `www.googleapis.com` und `oauth2.googleapis.com`, Port 443.
Sicherheits-, Lizenz-, Datenschutz- und Betriebsfolgen: Threat Model kurz: gestohlenes Token erlaubt Lesen des gesamten Drive (Schutz: Verschlüsselung mit Master-Key, Widerruf im Google-Konto); untergeschobene Anmeldeadresse (state, PKCE, Sitzung, 10 Minuten); Vermischung zweier Konten (Vergleich der Google-Nutzer-ID); bösartige Dateinamen (Pfadbereinigung); Datenabfluss aus `core` (Egress-Liste). Keine neue Laufzeitabhängigkeit.
Tests / Migration / Rollback: tests/test_gdrive.py und tests/e2e_ui.py gegen simuliertes Google. Konten ohne `type` gelten als Import-Ordner.
Offene Einschränkungen: nie gegen ein echtes Google-Konto getestet; Egress-Prozess und Compose ungetestet; ein Worker, ein großer Erstlauf verzögert andere Konten; Kommentare, Freigaben und alte Dateiversionen von Google werden nicht gesichert.

Nachtrag vom 26.12.2026 — Der Anzeigename lautet „Mobile Backup“. Technische Kennungen und Docker-Image bleiben unverändert.
