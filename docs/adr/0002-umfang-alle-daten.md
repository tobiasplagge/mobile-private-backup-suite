# ADR-0002: Umfang – alle Daten außer Passwörtern
Status: proposed (Umfangsziel vom Maintainer vorgegeben; Zugriffswege unbelegt)
Datum / Owner / Review: 25.12.2026 / project-lead / Review offen
Kontext und Anforderungen: Der Maintainer verlangt die Sicherung aller Daten außer Passwörtern. Bisher waren nur Photos und Drive vorgesehen.
Optionen / Quellen: siehe Spezifikation §1a; https://support.apple.com/102525 , https://support.apple.com/121539 , https://support.apple.com/102651 , https://www.davx5.com/tested-with/icloud , https://blog.elcomsoft.com/2026/06/downloading-ios-26-icloud-backups/
Entscheidung: IMAP/CalDAV/CardDAV für Mail, Kalender, Kontakte; Spikes für Notizen, Erinnerungen und weitere Daten; lokales Gerätebackup statt Download des iCloud-Backups.
Sicherheits-, Lizenz-, Datenschutz- und Betriebsfolgen: app-spezifische Passwörter mit Schreibrechten im Vault; Geräte-Kopplung und USB/LAN-Zugriff; sehr sensible Daten (Nachrichten, Health); neue Abhängigkeiten brauchen Lizenz-Audit.
Tests / Migration / Rollback: Spikes IBS-021 bis 023, Read-only-Negativtests, Restore je Bereich. Noch keine Daten zu migrieren.
Offene Einschränkungen: Gerätebackup verschlüsselt (entschieden 25.12.2026); Vollständigkeit kann nicht zugesagt werden.
