# Agenten und Skills in VS Code
Die neun Rollen liegen in `.github/agents/*.agent.md`. Zehn skillbasierte, portable Arbeitsabläufe liegen in `.agents/skills/<name>/SKILL.md` (Codex), in `.github/skills/<name>/SKILL.md` (Copilot) sowie in `.claude/skills/<name>/SKILL.md` (Claude Code). Diese sind identisch; beim Ändern alle drei synchron halten. Die Rollen für Claude Code liegen in `.claude/agents/<name>.md`; Projektregeln lädt Claude Code über `CLAUDE.md`, das AGENTS.md importiert. Root AGENTS.md ist Quelle für allgemeine Regeln. Ein KI-Client muss die jeweilige Format-/Pfad-Unterstützung haben; nach Öffnen des Workspace in Agent Customizations kontrollieren. Rollen allein erzwingen keine Tool-Sandbox. Keine konfigurierten Automationen, MCP-Server oder eigenständigen Agenten-Prozesse.

Offizielle VS Code-Referenzen:
- https://code.visualstudio.com/docs/agent-customization/custom-agents
- https://code.visualstudio.com/docs/agents/reference/agent-skills-reference
- https://code.visualstudio.com/docs/agents/guides/customize-copilot-guide

## Rollen
- **Projektleitung und Architektur** — Koordiniert die Entwicklung, Abhängigkeiten, ADRs und Freigaben. (IBS-001, 006, 019, 020; Integrationsführung aller Pakete)
- **Upstream- und Lizenzanalyse** — Analysiert icloudpd, rclone, Apple-Schnittstellen und Supply Chain ohne produktiven Zugriff. (IBS-002, 003–005 (Analyse), 019, 021–023)
- **Photos Provider Engineer** — Implementiert sicher lesenden icloudpd-Adapter, Assetgraph, Varianten, Raw und XMP. (IBS-004, 010, 011)
- **Drive Provider Engineer** — Implementiert lesenden rclone-/Go-Adapter für iCloud Drive. (IBS-005, 012, 028)
- **Backend und Storage Engineer** — Entwickelt Datenbank, persistente Jobs, unveränderlichen Storage und Restore. (IBS-007, 008, 013, 016, 024, 025)
- **API- und Frontend Engineer** — Baut FastAPI-REST, sichere Benutzerverwaltung und React/TypeScript-WebUI. (IBS-014, 015, 027)
- **Security und Privacy Reviewer** — Unabhängiger Security-Review für Read-only, Secrets, Mandanten, Supply Chain und Releases. (IBS-006, 009, 018; Review aller sicherheitskritischen Pakete)
- **DevOps und Release Engineer** — Plant Compose, NAS, CI/CD, sichere Artefakte und öffentliche GitHub-Sicherheitsfunktionen. (IBS-001, 017, 019, 026; Anteil 018)
- **QA und Recovery Engineer** — Erstellt überprüfbare Testmatrix, Failure Injection, reproduzierbare Restore-Belege. (IBS-018, begleitend IBS-007–017)

## Skills
- **ibs-task-workflow** — Entwickelt ein IBS-Arbeitspaket kontrolliert vom Briefing bis zum Review.
- **ibs-upstream-audit** — Prüft Release-Tags, Upstream-Quellcode, Lizenzen und Apple-Capabilities.
- **ibs-photos-metadata** — Inventarisiert iCloud Photos, Originale, Live/RAW/Edits und Apple-Metadaten verlustarm.
- **ibs-drive-inventory** — Inventarisiert iCloud Drive sicher und versioniert Pfade, IDs und Dateien.
- **ibs-auth-secrets** — Entwickelt sichere Apple-Authentifizierung, MFA/ADP und verschlüsselte Provider-Sessions.
- **ibs-immutable-backup** — Implementiert versionssichere und crash-konsistente Backup-Ingest-Pipeline.
- **ibs-restore-validation** — Stellt Backup-Versionen offline wieder her und prüft Integrität und Katalog-Rebuild.
- **ibs-security-review** — Führt einen unabhängigen Threat-Model-, Code-, Privacy- und Supply-Chain-Review durch.
- **ibs-ci-release** — Richtet GitHub-Sicherheit, reproduzierbare CI, Docker und Release-Gates ein.
- **ibs-qa-evidence** — Validiert Arbeitspakete mit synthetischen Testdaten und dokumentierter Fehler-/Restore-Evidenz.
