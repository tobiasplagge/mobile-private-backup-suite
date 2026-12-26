---
name: ibs-task-workflow
description: "Entwickelt ein IBS-Arbeitspaket kontrolliert vom Briefing bis zum Review."
---
# ibs-task-workflow

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Identifiziere ID in docs/ENTWICKLUNGSARBEITSPAKETE.md und project/tasks.json, prüfe aktuelle Status, Abhängigkeiten, Scope und Owner.
2. Plane kleinste vertretbare Änderung und Negative Tests. Bei fehlender Capability erst Spike; kein Architekturwechsel ohne ADR.
3. Implementiere nur im freigegebenen Pfad; bestehende Tests, Diffs und Secret-Checks prüfen.
4. Führe passende dokumentierte Checks aus. Dokumentiere Version/Befehl/Exitcode, übersprungene Checks und Blocker.
5. Schreibe Handoff nach templates/HANDOFF.md; ändere Status erst nach unabhängiger Review und Gate.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
