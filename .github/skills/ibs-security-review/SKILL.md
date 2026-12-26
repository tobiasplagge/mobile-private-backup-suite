---
name: ibs-security-review
description: "Führt einen unabhängigen Threat-Model-, Code-, Privacy- und Supply-Chain-Review durch."
---
# ibs-security-review

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Ermittle Schutzgüter/Grenzen, Inputquellen und plausible Missbrauchspfade. Priorisiere Account-/Cloud-/Storage-/Secret-Risiken.
2. Prüfe alle direkten und indirekten Mutation APIs, IDOR, TLS/SSRF/redirect, Traversal/Symlink, Parserlimits, CSRF/CSP, Log-Redaction.
3. Prüfe Pinning/Lizenzen, GitHub Actions least privilege, untrusted PRs, CI-Secrets, SBOM, Container-Runtime-Isolation.
4. Reproduzierbare Findings mit Schweregrad, Pfad/Zeile, Auswirkungen und Fix; eindeutige Testevidenz, keine Selbstabnahme.
5. Stop bei Secrets/PII im Public-Diff oder ungeklärtem kritischen Risiko; eskaliere an Maintainer.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
