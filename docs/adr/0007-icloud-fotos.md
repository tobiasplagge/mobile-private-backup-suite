# ADR-0007: iCloud Fotos direkt (Beta)
Status: proposed. 27.12.2026 · IBS-003/004/010 (Teilumfang) · Security-Review offen, nie gegen ein echtes Konto getestet.

## Kontext
Der Maintainer will iCloud direkt sichern und im Container testen. Apple bietet keine offizielle Schnittstelle. Der zunächst geplante getrennte Spike entfällt; der erste echte Test findet mit einem Testkonto in der Anwendung statt.

## Entscheidung
- Bibliothek `pyicloud_ipd` aus icloudpd v1.36.2 (MIT), Commit 7c6eb784, als geprüftes Quellarchiv beim Image-Bau (`deploy/fetch_icloud.py`). Keine Downloader- oder Löschlogik von icloudpd im Image.
- Nur lesend: jede HTTP-Anfrage der Bibliothek läuft durch eine Allowlist in `ibs_core/icloud.py` (Anmeldung, Freigabe, drei Fotoabfragen, Download). Der Egress-Filter erlaubt nur die zugehörigen Apple-Hosts.
- Gespeichert wird die Sitzung (Cookies, Trust-Token) im verschlüsselten Zustand. Während eines Laufs liegt sie in `/tmp` (tmpfs). Das Passwort wird nur auf ausdrücklichen Wunsch gespeichert. Ein abgelehntes Passwort wird nicht automatisch wiederholt.
- Erweiterter Datenschutz: Abfrage bei der Einrichtung. Vor jedem Lauf wird die Freigabe geprüft und bei Bedarf angefordert (bis zu zwei Minuten). Ohne Bestätigung schlägt der Lauf fehl und wird erst zum nächsten Termin wiederholt.
- Gesichert: Originale, Live-Photo-Video, RAW-Alternative, bearbeitete Fassung, ausgeblendete Elemente, je Element der Datensatz mit allen Feldern, die Apple auf die Abfrage der Bibliothek liefert (nicht zwingend alle vorhandenen), ohne Download-Links und Schlüsselmaterial. Vorschaugrößen nicht.

## Bedrohungen
Gestohlener NAS samt Master-Key: Zugriff auf die Apple-Sitzung, die weit mehr als Fotos erlaubt (kein Nur-Lese-Scope bei Apple). Gegenmittel: Master-Key getrennt aufbewahren, Sitzung unter appleid.apple.com widerrufen. Kompromittierte Bibliothek: fester Commit mit Prüfsumme, Allowlist und Egress-Filter begrenzen Ziele, ersetzen aber keinen Review. Kontosperre durch Fehlversuche: Drosselung, keine automatische Wiederholung.

## Nicht gesichert oder unbelegt
Alben-Zuordnung, geteilte Mediathek, „Zuletzt gelöscht“, iCloud Drive und alle anderen Bereiche. Apples Prüfsummen sind nicht verifiziert (Vergleich nur über die Größe, lokal SHA-256). Sitzungsdauer, Verhalten mit erweitertem Datenschutz, große Mediatheken und Sicherheitsschlüssel sind unbelegt.

## Tests und Rollback
tests/test_icloud.py: Ablauf mit nachgestellter Bibliothek; Anmeldung mit echter Bibliothek gegen nachgestellte Apple-Antworten. Kein Datenformatwechsel: neue Quellenart `icloud`. Rückbau durch Entfernen der Quellenart; vorhandene Stände bleiben lesbar.
