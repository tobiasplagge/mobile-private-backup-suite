# Zusammenarbeit im KI-Entwicklerteam

## Verantwortlichkeiten
- Project Lead: Aufgabenplanung, Abhängigkeiten, ADRs, Verträge, Integration und Review-Koordination.
- Upstream Researcher: Code-/Release-/Lizenz-Audit und Capability-Matrix.
- Photos Provider: icloudpd, Photo-Assetgraph und Metadaten.
- Drive Provider: rclone/Go, Drive-Inventar und Streams.
- Backup Engineer: DB, Scheduler, Storage, Versionsmodell, Restore.
- API & Web: REST, Admin/RBAC, React, Fehlerzustände.
- Security Reviewer: Threat Model, Secrets Vault, unabhängige Security-/Privacy-Review.
- DevOps Release: Docker, GitHub CI/CD, Lieferkette und Operations.
- QA Recovery: Contract-, Failure- und Offline-Restore-Tests.

Rollenbeschreibungen sind keine automatisch laufenden Prozesse, keine privilegierten Tool-Freigaben und kein tatsächliches Agententeam. In einer Laufzeit mit autorisierter Multi-Agent-Unterstützung kann Lead unabhängige Pakete delegieren, sonst Rollen nacheinander verwenden. Keine parallelen Schreibzugriffe auf dieselben Dateien; separate Branches/Worktrees und Integrationsreview. Jede Änderung nur aus dem dokumentierten Scope.

## Ablauf
1. Check-in: AGENTS.md, Aufgabenplan, Statusdatei, letzte ADRs/Handoffs, git status und bestehende Tests lesen.
2. Aufgabenstatus: planned -> ready -> in_progress -> review -> done. blocked jederzeit mit konkretem Blocker. Ready setzt erledigte Abhängigkeiten und externe Freigaben voraus. Review ist keine Freigabe. Done nur nach dokumentierter Abnahme.
3. Ticketbrief: ID, Owner, Abhängigkeiten, erlaubte Pfade, Scope/Nicht-Scope, Sicherheitsrisiken, tests/evidence, Reviewer. Vorlage templates/TASK.md.
4. Branch `feat/IBS-xxx-...` oder `fix/IBS-xxx-...`, kleine Commits, Tests vor Merge. Kein Force-Push/main, keine parallelen DB-Migrationen ohne Koordination.
5. Handoff: templates/HANDOFF.md, Evidenz, nächste Schritte, keine Secrets. project/tasks.json aktualisieren, Blocker nicht überschreiben.
6. Review: unabhängiger QA und bei Security-Relevanz Security Reviewer. Lead prüft vertragsübergreifende Auswirkungen. Maintainer entscheidet Lizenz, Push/Release, Live-Test und Produktionsbetrieb.
7. Upgrade und Migration: ADR, Sicherung, Restore-/Regressionstests, reversible Rollback-Schritte vor Freigabe.
8. Stop statt Spekulation: fehlende Feature-Evidenz oder uneindeutige API-Ergebnisse verpflichtend als unknown/blocker markieren. Keine simulierten Erfolgsmeldungen.

## Freigabepunkte
M0: Upstream/Auth/Photos/Drive-Spikes, Lizenz- und Threat Model. M1: Core ohne UI, Restore-Bytegleichheit. M2: UI und isolierte Accounts, Docker/Recovery. M3: Release-Gate inklusive Sicherheit, Restore und dokumentierte Lücken. Keine Live-Apple-Tests oder automatische Releases ohne ausdrückliche Freigabe.

Statusdatei ist maschinenlesbarer Plan, kein externer Scheduler. Arbeitsstände nur tatsächlich bestätigter Ausführung eintragen. JSON-Format mit `python -m json.tool project/tasks.json` prüfen.
