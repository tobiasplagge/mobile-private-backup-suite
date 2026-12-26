# GitHub- und Release-Sicherheitsplan
Öffentliches Repository, private Installation. Sicherheitsmaßnahmen sind **geplant, noch nicht aktiviert**. Vor Repo-Anlage und Konfiguration Existenz, Konto und Permissions prüfen; aktuelle GitHub-Dokumentation und Tarifverfügbarkeit verifizieren.

## Repo-Initialisierung IBS-001
- main, PR-basiert, keine Force-Pushes; Ruleset/Branch protection mit erforderlichen Statuschecks, Review (soweit praktikabel), Admin-Ausnahmen bewusst dokumentieren.
- Default workflow permissions read; per job nur nötige write-Rechte. Keinen PAT/Apple-Zugang in öffentlichen Workflows; keine untrusted PRs mit Secrets. Keine gefährliche Ausführung von fremdem Code mit pull_request_target.
- Security.md, Private Vulnerability Reporting prüfen, Secret scanning + Push Protection, Dependabot alerts/updates/security updates, CodeQL (Python/Go/JS erst nach Code-Basis), Dependency Review soweit verfügbar.
- GitHub Actions auf vollständige geprüfte Commit-SHAs pinnen. Lockfiles, reproducible build.
- OpenSSF Scorecard, Trivy/OSV, SBOM SPDX/CycloneDX, Cosign-signierte Images bzw. GitHub Attestations nach Prüfung, GHCR ausschließlich freigegebene Releases.
- Keine automatische Dependabot-Merge-Freigabe. CI und Restore-Gates bei Updates.
- CODEOWNERS erst mit echten Maintainers; nicht erfundene Review-Accounts. Issues anhand Backlog erst nach Remote-Zugang.

## Verifikation
Pro Einstellung: verfügbar / aktiv / nicht verfügbar / nicht geprüft; Link oder Screenshot ohne Secrets; Datum, Reviewer, Grund. Keine Platzhalter-Workflow-Dateien als aktiv deklarieren. Prüfkommandos im README erst hinzufügen, wenn sie reproduzierbar laufen. Public Push erst nach Secret-/Privacy-Review.

Quellen für IBS-001: https://docs.github.com/en/code-security ; https://docs.github.com/en/actions/security-for-github-actions ; https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository .
