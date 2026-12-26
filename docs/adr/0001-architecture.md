# ADR-0001: Eigenständige Suite mit separaten Providern
Status: proposed (als Architekturgrundlage, Spike erforderlich).
Entscheidung: Python/FastAPI/React und PostgreSQL-Katalog/Queue, icloudpd-Adapter für Photos, rclone CLI-Spike und Go Reader für Drive, content-addressed Storage mit signierten Manifests. Kein tiefer monolithischer Fork. Originalbytes unverändert, jederzeit offline wiederherstellbar.
Offen: tatsächliche API-Capabilities, Session-Sharing, Commit-Pins, Ressourcenverbrauch und Live-Auth; IBS-002 bis 006 liefern Belege. Alternativen und Tradeoffs in docs/UPSTREAM-ANALYSE.md. Vor Implementierung Review und Annahme dokumentieren.
