---
name: ibs-auth-secrets
description: "Entwickelt sichere Apple-Authentifizierung, MFA/ADP und verschlüsselte Provider-Sessions."
---
# ibs-auth-secrets

## Voraussetzungen
Lies die universellen Regeln in AGENTS.md und die einschlägigen Abschnitte von docs/TECHNISCHE-SPEZIFIKATION.md, docs/ENTWICKLUNGSARBEITSPAKETE.md sowie docs/TEAM-WORKFLOW.md. Arbeite nur mit autorisierten Daten und freigegebenem Scope.

## Workflow
1. Pro Account/Provider getrennte State Machine; Apple-Zustimmungsflow respektieren, bei MFA/ADP pausieren. App-spezifisches Passwort für rclone nicht voraussetzen.
2. Nur HTTPS/loopback Admin, kurzlebige Challenge, bind an Account/Admin. Keine MFA-Persistenz, keine Credentials in argv/env/Logs.
3. Speichere Session nur mit AEAD, Key-ID/AAD/Nonce und separatem Schlüssel; tmpfs mit restriktiven Rechten. Passwort nur explizites Opt-in.
4. Token-Verfall, Reauth und ADP-Denial behandeln, keine unendlichen Retries. FIDO nur bei verifiziertem Flow.
5. Test Secret-Canaries, Rotation, falsches Konto/Key, TTL, Logout/Disconnect, Recovery; kein Apple-Livetest ohne Freigabe.

## Ausgabe
Arbeitspaket-ID, Resultat und Status, tatsächliche Evidenz, relevante Pfade, Risiken/Abweichungen, Restaufgaben. Folge templates/HANDOFF.md; ungeprüfte Annahmen ausdrücklich markieren. Stoppe vor produktiven Änderungen und bei fehlender Freigabe.
