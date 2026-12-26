---
name: ibs-ci-release
description: "Richtet GitHub-Sicherheit, reproduzierbare CI, Docker und Release-Gates ein."
---
# ibs-ci-release

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Prüfe Zielrepo/Visibility/Permissions, GitHub-Plan und aktuelle offizielle Docs; keine Settings als aktiv deklarieren ohne Nachweis.
2. Definiere Build-/Test-Kommandos pro Sprache; pin Actions auf geprüfte SHAs und Dependencies/Images auf reproduzierbare Pins.
3. CodeQL, Dependabot, Secret Scanning/Push Protection, Scorecard, OSV/Trivy, SBOM/Cosign je real verfügbar; scan zuerst, dann Release.
4. Öffentliche PRs laufen ohne Secrets; keine gefährlichen pull_request_target Checkout-Ausführungen. Publish limitiert auf autorisierte Release-Pipeline.
5. Gate: vollständige Tests/Restore, Security-Review, Notes/Notices, signierte Digests, Rollback; tatsächliche Settings dokumentieren.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
