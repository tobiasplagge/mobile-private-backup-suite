---
name: ibs-drive-inventory
description: "Inventarisiert iCloud Drive sicher und versioniert Pfade, IDs und Dateien."
---
# ibs-drive-inventory

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Nur lesende Adapterfunktionen. CLI-Spike lsjson/cat, Go API Reader bei nachgewiesenem Rohdatenbedarf. Kein mount, sync, move, delete, RC.
2. Liste alle sichtbaren Wurzeln rekursiv, inklusive leerer Ordner; Rohname, sichere ID, Elternbeziehung, Revision, Zeitstempel und Größen sichern.
3. ETag nicht als Hash behandeln. Rename anhand verifizierter ID; unsichere Revision neu downloaden oder als nicht belegbar markieren.
4. Range/Revision und HTTPS-Redirects prüfen, lokale SHA-256/Bytezahl und dateisystem-sichere Pfade.
5. Vollständigkeit vor Tombstones prüfen; niemals lokales Archiv löschen. Test Sondernamen, Unicode, Änderungen gleicher Größe und leere Folder.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
