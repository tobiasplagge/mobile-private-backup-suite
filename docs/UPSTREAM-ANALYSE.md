# Upstream-Analyse — Mobile Private Backup Suite
**Stand:** 25.12.2026 · statische Quellcode-/Dokumentationsprüfung, kein Apple-Livetest.

## Ergebnis
Empfohlen ist ein eigenständiges Suite-Repository mit zwei eng gekapselten Providern. Photos nutzt die Python-Asset-Strukturen von icloudpd; Drive startet mit rclone als lesendem Adapter. Für volle Drive-Metadaten wird ein kleiner Go-Reader auf Basis des rclone-API-Pakets erprobt, statt einen zweiten vollständigen Fork zu pflegen. Die Suite besitzt Katalog, Versionen, Restore und UI. Apples Webschnittstellen sind nicht öffentlich stabil zugesichert; kein Versprechen absolut vollständiger iCloud-Wiederherstellung.

## Untersuchte Releases und Lizenzen
| Projekt | Release | Release-Kurzcommit | Lizenz | Entscheidung |
|---|---|---|---|---|
| icloudpd | 1.36.2, 12.12.2026 | 7c6eb78 | MIT, Nathan Broadbent 2016 | Photos-Adapter, schlanker Patch falls nötig |
| rclone | 1.76.1, 09.12.2026 | 90b51bb | MIT, Nick Craig-Wood | Drive-Leseadapter, Go-Reader-Spike |

Quellen: [icloudpd Releases](https://github.com/icloud-photos-downloader/icloud_photos_downloader/releases), [Lizenztext](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/LICENSE.md), [rclone Releases](https://github.com/rclone/rclone/releases), [COPYING](https://github.com/rclone/rclone/blob/v1.76.1/COPYING).
MIT erlaubt insbesondere Modifikation und Weitergabe unter Erhalt der Copyright- und Lizenzhinweise. Keine pauschale Aussage über sämtliche transitiven PS-/Go-/Node-/Container-Abhängigkeiten; SPDX/SBOM, Notices und Lizenz-Matrix vor Distribution. Suite-Lizenz separat entscheiden (Vorschlag MIT, nach Freigabe). Apple-Dienstbedingungen, private Schnittstellen und Marken separat prüfen; keine offizielle Apple-Zugehörigkeit suggerieren.

## A. icloudpd — geprüfte Python-Quelldateien am Release-Tag

| Pfad | Beobachtung / Relevanz |
|---|---|
| [src/pyicloud_ipd/services/photos.py](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/src/pyicloud_ipd/services/photos.py) | L215–774 PhotoLibrary/PhotosService: Alben, Ordner, private/geteilte Libraries, hidden/recently deleted, Zone-IDs. L775–1044 PhotoAlbum: Listing/Pagination. L1046–1344 PhotoAsset: Master- und Asset-Records; recordName als ID, Datums-/Dimensionen-Eigenschaften, Varianten. |
| [src/pyicloud_ipd/base.py](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/src/pyicloud_ipd/base.py) | L325–638 Auth, Token, SRP, Raw-Password-Pfad; L669–705 Session-/Cookiepfade und MFA-Status. L724–960 SMS, Push, Code, Trust, L962–1084 Security-Key, L1085–1144 PCS-Freigabe. Nicht jeden Login-Zweig pauschal als SRP-only bezeichnen; Audit des Fallbacks erforderlich. |
| [src/icloudpd/base.py](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/src/icloudpd/base.py) | L343–608 Multi-User-Pass; L904 ff Download-Orchestrierung; L1151 ff XMP; L1182 ff Live Photos. Enthält auch Löschpfade — niemals ungefiltert exponieren. |
| [src/icloudpd/download.py](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/src/icloudpd/download.py) | Download mit Wiederholungen und Range-/Content-Range-Prüfungen; Dateizeit wird auf Asset-Aufnahmezeit gesetzt. Keine Gleichsetzung von Dateisystem- und Cloud-Metadaten. |
| [src/icloudpd/xmp_sidecar.py](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/src/icloudpd/xmp_sidecar.py) | XMP-Mapping, Base64/Plist/JSON/Zlib-Decoding, GPS, Caption, Keywords, Orientierung, Rating. Nicht dekodierbare Werte können entfallen. Kein verlustfreier Raw-Metadatenexport. |
| [docs/metadata.md](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/docs/metadata.md) | Sidecar pro Größe, außer Live-Photo-MOV; Aktualisierung je Lauf. EXIF-Datum-Option verändert JPEG-Bytes. |
| [docs/authentication.md](https://github.com/icloud-photos-downloader/icloud_photos_downloader/blob/v1.36.2/docs/authentication.md) | MFA per Code, SMS, FIDO (nicht in der WebUI), Passwortanbieter und ADP-Webzugriff dokumentiert. |

**Konkrete Erweiterung:** Ein typisierter Read-only-Adapter exportiert pro Library den vollständigen fachlichen Master-/Asset-Record inkl. unbekannter Felder, Album-/Ordner-Membership, Rollen, VersionSize, Restore-Namen, IDs, Quellenzeit, beobachtete Varianten und nicht dekodierbare Rohwerte. Das private Attributpaar _master_record/_asset_record wird am Adapter gekapselt; bevorzugt einen öffentlichen Export-Hook upstream beisteuern. Kurzlebige Download-URLs, Cookies und Secrets vor Persistierung redigieren; kein blindes HTTP-Dumping. Raw-Export wird nicht durch XMP ersetzt.

PhotoAsset-Varianten im Code: resOriginal, resOriginalAlt, resJPEGFull (adjusted), resOriginalVidCompl (Live), resJPEGMed/Thumb, resVidMed/Small; Videos haben Original und kleinere Ressourcen. Die Variante enthält Größe, URL, Typ und Apple-Checksumme; Format/Verifikation des Apple-Checksums gesondert untersuchen. Nicht automatisch Originalqualität kleinerer Ressourcen behaupten; editierte Live-Variante kann auf verfügbare Medium- oder Original-Ressource zeigen. Alle tatsächlich angebotenen unterschiedlichen inhaltlichen Varianten sichern; Thumbnail-/Proxy-Varianten erfassen und standardmäßig mit archivieren, wenn sie nicht bereits identisch sind. Die vollständige Apple-Edit-Historie ist nicht nachgewiesen.

XMP enthält Caption, Beschreibung, Keywords, Koordinaten/Höhe/Geschwindigkeit/GPS-Zeit, Aufnahmedatum mit Offset, Orientierung (nicht bei bereits aufrecht gerenderten Anpassungen), Bewertungen (Favorit 5, hidden/deleted -1), Screenshot-Kennzeichnung. Favorit und Hidden separat in JSON speichern, da Rating verlustbehaftet ist. Plist/CRDT/Binär-Edits nicht verlieren, selbst wenn kein Decoder existiert. XMP nicht bei jedem Lauf überschreiben; durch Manifest revisionieren. Ergänzend ExifTool read-only auf Originaldateien, getrennte Darstellung eingebetteter vs. Cloud-Daten.

## B. rclone — geprüfte Go-Quelldateien am Release-Tag

| Pfad | Beobachtung / Relevanz |
|---|---|
| [backend/iclouddrive/iclouddrive.go](https://github.com/rclone/rclone/blob/v1.76.1/backend/iclouddrive/iclouddrive.go) | Fs/Object, directory cache, List (L223 ff), Object ID/Metadata/Open (L811–887); Hashes L145–147 = none, Hash L837–839 unsupported. Enthält auch Purge/Put/Remove/Move. |
| [backend/iclouddrive/api/drive.go](https://github.com/rclone/rclone/blob/v1.76.1/backend/iclouddrive/api/drive.go) | GetItemsByDriveID (L49), GetDocByPath/ItemID, GetItemsInFolder (L186), GetDownloadURLByDriveID (L211), DownloadFile (L246); mutation APIs ab L266; DriveItem L832–860 mit IDs, Parent, ETag, DateCreated/Modified/Changed, Size, Zone u.a. |
| [backend/iclouddrive/api/client.go](https://github.com/rclone/rclone/blob/v1.76.1/backend/iclouddrive/api/client.go) | L38–84 Setup/PCS service scoping; L86–105 Wiederanmeldung bei bestimmten Fehlern, L106–168 Auth/PCS; lokale Caches L169–205. |
| [docs/content/iclouddrive.md](https://github.com/rclone/rclone/blob/v1.76.1/docs/content/iclouddrive.md) | Drive + Photos-Service, SRP/2FA, ADP/PCS, rclone trust token ca. 30 Tage laut Doku. Photos-Remote read-only mit Libraries, Alben und MOV-Companions. Photos-Metadaten: width, height, added-time, favorite, hidden; system metadata nicht für Drive. |

**Entscheidung:** CLI-PoC ausschließlich mit erlaubten Leseoperationen (lsjson, cat) ohne Mount/RC-Server. Ermittelt, welche IDs, Zeiten und Pfade tatsächlich über JSON verfügbar sind. Der CLI-Standard bietet nicht sämtliche DriveItem-Felder. Go-Reader kapselt nur Listing/Detail/Download aus dem API-Paket, serialisiert fachliche Rohdatensätze vor typisierter Verengung (Patch/Hook falls nötig), exportiert Drive-IDs/ETags/Erstellungs-/Änderungszeit und unbekannte Felder. Ein offener Fork ist nur bei notwendigem API-Hook gerechtfertigt. ETags sind Versionsindikatoren, keine kryptografischen Checksums. SHA-256 lokal über alle empfangenen Bytes; ohne serverseitige prüfbare Prüfsumme nicht kryptografisch nachweisen, dass Apple exakt den ursprünglichen Upload liefert. Range-Fortsetzung erst nach stabiler Remote-Identität und validiertem Content-Range.

Drive-Namens-/Unicode-Kollisionen und absichtliche Pfad-Traversals behandeln. [GHSA-3vxh-3pcx-9m8q](https://github.com/rclone/rclone/security/advisories/GHSA-3vxh-3pcx-9m8q) benennt für mehrere Backends inklusive eingeschränkter iCloud-Photos-Konstellation ein Namensproblem, betroffen bis 1.75.0, Patch 1.75.1. Die Baseline liegt darüber; dies ersetzt keine vollständige Advisory-/CVE-Prüfung. Keine Schreiboperationen auf der Quelle; Go-Adapter darf ausschließlich explizit erlaubte Methoden anbieten. Apple-Auth hat keine zugesicherte read-only Scope; kompromittierter Trust Token ist daher hochsensibel.

## C. Gemeinsame Auth und Grenzen
- Separater fachlicher Account mit unabhängigen Provider-Sessions, initial beide Provider einzeln autorisieren, sofern ein sicherer gemeinsamer Session-Hook nicht nachgewiesen ist. Keine Cookie-Übersetzung zwischen Python und Go erfinden.
- Reguläres Apple-Kontopasswort + MFA, keine App-spezifischen Passwörter für rclone. rclone obscure ist keine sichere Verschlüsselung ([Doku](https://rclone.org/commands/rclone_obscure/)).
- ADP bei beiden dokumentiert: Webzugriff aktivieren, auf vertrauenswürdigem Apple-Gerät gezielt freigeben. [Apple Support](https://support.apple.com/en-gb/102630) erläutert temporäre Freigabe und Kategorien. Nicht versprechen, dass Freigaben dauerhaft funktionieren. Kein Abschalten von ADP als Voraussetzung erzwingen. FIDO bei icloudpd lokal dokumentiert; Browser-/rclone-FIDO-Unterstützung nicht nachgewiesen.
- Regelmäßige Reauth kann nötig sein, auch vor der dokumentierten rclone-Trust-Token-Dauer; Pausenstatus und Benachrichtigung statt aggressiver Wiederholung.
- Nicht verifiziert: Shared Albums außerhalb Shared Photo Library, alle alten Dateiversionen vor Erstbackup, Personen/Face Recognition, Memories, vollständige Edit-Historie/AAE, Paketdateien/Ressourcenforks, Drive-Freigaben und iCloud-Sonderordner. Separat im Capability-Report aufschlüsseln.
- Release-Tag-Dateien wurden per GitHub Connector gelesen; öffentliche Doku zusätzlich geprüft. Kein Build, keine Quellcode-Vollrevision aller Dateien, keine Live-Apple-Funktionsprüfung. Ausgewählte Blob-SHAs verifiziert; vollständige Commit-Pins und Dependency-Audit sind P0.

## GitHub-Ziel (aktualisiert)
Öffentliches Repository: tobiasplagge/mobile-private-backup-suite; selbst gehostete private Installation. Kein Remote-Repository angelegt oder bestätigt, keine bestehenden Repositories verändert. Keine privaten Konto-, Organisations- oder Berechtigungsdaten in öffentliche Dokumente aufnehmen.
