---
name: ibs-upstream-audit
description: "Prüft Release-Tags, Upstream-Quellcode, Lizenzen und Apple-Capabilities."
---
# ibs-upstream-audit

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Fixiere Projekt, Release, vollständigen Commit, Quellenlink, Hash/Signatur; offizielle Docs und konkrete Source-Pfade prüfen.
2. Untersuche benötigte Methoden, Mutationspfade, SRP/Fallback, Sessions, ADP/PCS, Rückgabefelder, Fehler und Retry. Dokumentiere nachprüfbare Evidenz.
3. SPDX, transitive Lizenz-/CVE-Prüfung und Notice-Anforderungen; rclone obscure ist keine sichere Verschlüsselung.
4. Markiere jede Capability als sourced, code-verified, fixture-tested, live-tested, unavailable oder unknown; keine Login-Daten in Artefakten.
5. Empfehlung (pin / minimal patch / block) mit ADR, Regression und Rollback.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
