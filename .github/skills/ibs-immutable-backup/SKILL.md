---
name: ibs-immutable-backup
description: "Implementiert versionssichere und crash-konsistente Backup-Ingest-Pipeline."
---
# ibs-immutable-backup

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Prüfe account scope, Leases/Fencing, expected resources und disk headroom.
2. Staging exklusiv, Streaming-Hash/Bytecount, Revision und Range validieren, fsync; no-clobber Blob-Commit. Bestehende Blobs verifizieren.
3. Signiere kanonisches Manifest und committe atomar; Katalog rekonstruierbar, keine DB-Zusage vor validem Manifest.
4. Nur vollständige Scans als complete; Fehler mit Scope/Details, letzter guter Stand bleibt. Remote-Delete ist nur Beobachtung, keine physische Löschung.
5. Test crash/ENOSPC/race/corruption/restart; Restore-Nachweis und keine ausgedachten Hashes.

Ablage immer verschlüsselt (ADR-0003): HMAC-Objektnamen, kein Klartext auf Datenträgern.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
