---
name: ibs-photos-metadata
description: "Inventarisiert iCloud Photos, Originale, Live/RAW/Edits und Apple-Metadaten verlustarm."
---
# ibs-photos-metadata

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Ermittle Library/Zone, stabile Asset-ID, Master/Asset-Record, Album-/Ordnerbeziehungen, alle angebotenen Ressourcentypen.
2. Trenne Original, Alternative, adjusted, Live-MOV und Derivate. Originalstream unverändert; jede Ressource mit SHA-256, Größe, Rolle.
3. Redigiere Transportsecrets und bewahre fachliche unbekannte/opaque Felder inkl. Base64 und Datentyp. XMP und EXIF/QuickTime-Auswertung read-only separat.
4. Vergleiche Metadatenhashs, erzeuge Version bei Metadata-only-Änderung. Zeit/Offset niemals erfinden, Favorit/hidden getrennt.
5. Coverage pro Feld/Ressource mit present/absent/not_exposed/unsupported/error/redacted_secret; dokumentiere Tests, nicht zugängliche Alben/Edits/Personen.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
