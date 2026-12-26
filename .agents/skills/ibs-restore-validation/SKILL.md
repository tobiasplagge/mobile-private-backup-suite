---
name: ibs-restore-validation
description: "Stellt Backup-Versionen offline wieder her und prüft Integrität und Katalog-Rebuild."
---
# ibs-restore-validation

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Account und Restore-Berechtigung prüfen, Snapshot/Manifest/Sig auswählen, Mapping aus sicheren Namen erzeugen.
2. Validiere Blob-Hash/Größe und sichere Kopie in neues Exportverzeichnis; kein Hardlink in editierbare Exporte, kein Apple-Schreiben.
3. Exportiere Original, XMP/Raw und Paar-/Albumrelationen; Zeitstempel soweit möglich, fehlende Daten ausdrücklich melden.
4. DB aus Manifests neu erzeugen, alte Version und Restore auf frischem Host testen, Hashvergleich protokollieren.
5. Berichte Soll/Ist, Defekte, Zeitbedarf und verbleibende nicht zugängliche Metadaten.

Restore entschlüsselt (ADR-0003); Hashvergleich über den Klartext, Test auch nur mit Recovery-Material.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
