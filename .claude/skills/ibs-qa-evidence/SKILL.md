---
name: ibs-qa-evidence
description: "Validiert Arbeitspakete mit synthetischen Testdaten und dokumentierter Fehler-/Restore-Evidenz."
---
# ibs-qa-evidence

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Leite Fälle aus Akzeptanzkriterien und Threat Model ab; isolierte, deterministische und synthetische Fixtures.
2. Test normal + negative paths: MFA/ADP/429/503, Range/Revision, partial listing, path/Unicode, secret leaks, cross-account, crash/disk full.
3. Verifiziere Bytegleichheit und Metadata-only-Versionen, Live/RAW-Beziehungen, Restore mit neuem Katalog.
4. Führe nur verfügbare echte Tests aus; protokolliere Befehl, Exitcode, Laufzeit, Version, nicht ausgeführte Fälle und Gründe.
5. Review gegen Definition of Done; bei Fehlern nicht done, präzise Repro und nächster Owner.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
