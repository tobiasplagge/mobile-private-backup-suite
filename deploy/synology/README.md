# Mobile Backup auf Synology DSM 7

[Docker-Compose-Beispiel öffnen](docker-compose.yml) · Auf GitHub über **Raw** als `docker-compose.yml` speichern.

Eine Datei genügt. Das Beispiel verwendet das veröffentlichte [Docker-Hub-Image 0.2.0](https://hub.docker.com/r/tobiasplagge/mobile-private-backup-suite/tags) mit festem Digest. Es benötigt weder Quellcode noch `.env` auf dem NAS.

**Vorabversion für Testdaten.** Das Release enthält Import-Ordner und den bisher simuliert getesteten Google-Drive-Zugriff. Die direkte iCloud-Verbindung fehlt. Die Compose-Konfiguration ist geprüft, der Betrieb auf Synology steht noch aus.

## 1. Speicherplatz auswählen

1. Im **Paket-Zentrum** den **Container Manager** installieren, sofern dein NAS ihn unterstützt. Das Image liegt für Linux AMD64 und ARM64 vor. Der bisherige CI-Test lief auf AMD64.
2. Unter **Speicher-Manager → Speicher** prüfen, welches Volume ausreichend Platz bietet. Ein vorhandenes Volume genügt. Für dieses Beispiel musst du keine Laufwerke initialisieren, neu formatieren oder vorhandene Speicherpools verändern.
3. Nur bei einem neuen NAS ohne Speicherpool den DSM-Assistenten **Jetzt erstellen** verwenden. Bei einem vorhandenen Pool mit freier Kapazität steht **Erstellen → Volume erstellen** zur Verfügung. Btrfs ist sinnvoll, sofern das Modell es unterstützt. Vor Änderungen an Laufwerken vorhandene Daten separat sichern.
4. Für die Planung die Größe der Quelldaten, aufbewahrte frühere Versionen, Vorschaubilder und Reserve berücksichtigen. Liegt der entpackte Import ebenfalls auf dem NAS, kommt er zusätzlich hinzu. Bei 500 GB Import und 500 GB Erstarchiv sind bereits ungefähr 1 TB belegt, bevor weitere Versionen hinzukommen. Alte Versionen werden nicht automatisch gelöscht.

[Synology – Volume erstellen](https://kb.synology.com/index.php/de-de/DSM/help/DSM/StorageManager/volume_create_volume?version=7)

## 2. Freigaben und Unterordner anlegen

Unter **Systemsteuerung → Freigegebener Ordner → Erstellen** die Freigaben `mobile-backup` auf Volume 1 und `mobile-backup-keys` möglichst auf einem separaten Datenträger erstellen. Den Projektordner unter der Freigabe `docker` anlegen. Falls diese fehlt, zuerst die Freigabe erstellen. Unterordner anschließend in **File Station** anlegen. Die Angaben `/volume1` und `/volume2` sind Beispiele für die tatsächlichen DSM-Pfade.

```text
/volume1/
├── docker/mobile-backup/           Projektordner für Container Manager
│   └── docker-compose.yml          entsteht beim Hochladen
└── mobile-backup/                  eigene DSM-Freigabe
    ├── archive/                    verschlüsselte Sicherungsstände
    ├── state/                      verschlüsselter Anwendungszustand
    ├── tls/                        Zertifikat und privater TLS-Schlüssel
    └── import/                     nur lesend im Container
        └── Testexport/             hier eine Testdatei ablegen
/volume2/
└── mobile-backup-keys/             separate DSM-Freigabe
    └── secrets/                    Master-Key und einmaliger Einrichtungscode
```

**NAS mit nur einem Volume** – Lege die zweite Freigabe ebenfalls auf Volume 1 an. Ändere in der YAML genau diese Zeile unter `core.volumes`:

```yaml
        source: /volume1/mobile-backup-keys/secrets
```

Die Freigaben haben getrennte Berechtigungen. Wer das gesamte Volume lesen kann, erhält unter Umständen sowohl Archiv als auch Schlüssel. Auch zwei Volumes im selben Speicherpool teilen sich physische Laufwerke. Den Recovery-Key immer separat außerhalb des NAS aufbewahren. Bei einer Kopie des Archivs niemals den Master-Key mitkopieren.

**Wichtig für den automatischen Neustart** – Alle Pfade müssen beim Start verfügbar sein. Bei verschlüsselten DSM-Freigaben die automatische Einbindung und deren Sicherheitsfolgen prüfen. Fehlende Bind-Ordner führen mit `create_host_path: false` zum Startfehler. Nach einem Ausfall zuerst die richtigen Datenträger einbinden. Niemals leere Ersatzordner über eine vorhandene Installation legen.

[Synology – Freigegebenen Ordner erstellen](https://kb.synology.com/index.php/de-de/DSM/help/DSM/AdminCenter/file_share_create?version=7) · [Docker – Bind-Mounts](https://docs.docker.com/reference/compose-file/services/#volumes)

## 3. Dienstkonto und Rechte

In **Systemsteuerung → Benutzer und Gruppe** einen lokalen Benutzer, z. B. `mobilebackup`, ohne Administratorrechte erstellen. Nur notwendige Freigaben erlauben. Die Kontodaten dieses Benutzers gehören nicht in die YAML.

| Ordner | Rechte für das Dienstkonto | Eingebunden in |
|---|---|---|
| `archive`, `state` | Lesen und Schreiben | core |
| `import` samt Unterordnern | Lesen und Ordner durchqueren | core, schreibgeschützt |
| `secrets` | Lesen und Schreiben | core |
| `tls` | Lesen und Schreiben | web |
| Projektordner | Nur für die DSM-Projektverwaltung nötig | kein Container |

Zugriff für normale NAS-Benutzer auf Schlüssel, Zustand, TLS und Archiv einschränken. Auf Freigabeebene Lesen/Schreiben für das Dienstkonto zulassen, dann in **File Station → Eigenschaften → Berechtigung** die effektiven Unterordnerrechte einschließlich Vererbung prüfen. Die Gruppe `users` benötigt keine pauschalen Schreibrechte. Das Importverzeichnis ist unabhängig davon im Container nur lesbar. Die dort abgelegten Quelldateien sind im Klartext vorhanden.

Falls die IDs unbekannt sind, SSH vorübergehend unter **Systemsteuerung → Terminal & SNMP** aktivieren und mit einem berechtigten DSM-Konto diese lesenden Befehle ausführen:

```sh
id -u mobilebackup
id -g mobilebackup
```

Erste Ausgabe = UID, zweite Ausgabe = GID. Beispielwerte 1026 und 100 ergeben `user: "1026:100"`. SSH danach wieder deaktivieren, falls sonst ungenutzt. Kein Root-Betrieb und kein `chmod 777` erforderlich.

## 4. Compose anpassen und starten

Die [docker-compose.yml](docker-compose.yml) lokal in einem Texteditor öffnen und folgende Werte prüfen:

| Einstellung | Beispiel | Anpassung |
|---|---|---|
| `user` im gemeinsamen Block | `1026:100` | IDs aus Schritt 3 |
| fünf `source`-Pfade | `/volume1/…`, `/volume2/…` | tatsächliche Pfade, Groß-/Kleinschreibung beachten |
| `IBS_HOSTNAMES` | `nas.home.arpa,192.168.1.10` | erreichbarer DNS-Name und LAN-IP, alternativ nur die IP |
| `web.ports` | `192.168.1.10:8443:8443` | feste LAN-IP des NAS. Bei Portkonflikt nur den mittleren Wert ändern |
| `IBS_BACKUP_TIME`, `IBS_TIMEZONE` | `"02:00"`, `Europe/Berlin` | tägliche lokale Startzeit |

1. **Container Manager → Projekt → Erstellen** öffnen. Projektname `mobile-backup`, Pfad `/docker/mobile-backup` in File Station auswählen.
2. Die angepasste `docker-compose.yml` hochladen oder ihren Inhalt im YAML-Editor einfügen. Web Station wird nicht benötigt. Projekt erstellen und starten.
3. In der Containerliste `core`, `egress` und `web` prüfen. Nur die HTTPS-Oberfläche veröffentlicht einen Port. Zugriff in der DSM-Firewall auf das eigene LAN begrenzen. Keine Router-Portfreigabe einrichten.
4. Im Protokoll von `web` den SHA-256-Fingerabdruck ablesen. Im Browser z. B. `https://192.168.1.10:8443` öffnen und das selbstsignierte Zertifikat vor Eingabe von Daten damit vergleichen.
5. Als berechtigter Administrator `mobile-backup-keys/secrets/setup-code.txt` lesen. Mit dem Code den ersten GUI-Administrator einrichten. Recovery-Key offline sichern und bestätigen.
6. In der GUI den Import-Ordner `Testexport` hinzufügen. Der erste Lauf startet automatisch. Anschließend **Jetzt prüfen** verwenden und eine Testdatei herunterladen und vergleichen. Der Download ist unverschlüsselt.
7. Bei einem geplanten Neustart prüfen, ob alle Dienste wieder laufen. `unless-stopped` berücksichtigt manuell gestoppte Container. Fällige Läufe werden nachgeholt, sofern das Projekt läuft und der Recovery-Key bestätigt wurde.

[Synology – Container Manager, Projekte](https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project) · [Google Drive einrichten](../../docs/GOOGLE-DRIVE.md)

### Optional per SSH statt Container Manager

Im Projektordner mit berechtigtem Docker-Zugang ausführen. Eine Installation nur über einen der beiden Wege verwalten.

```sh
cd /volume1/docker/mobile-backup
docker compose -p mobile-backup -f docker-compose.yml config --quiet
docker compose -p mobile-backup -f docker-compose.yml pull
docker compose -p mobile-backup -f docker-compose.yml up -d
docker compose -p mobile-backup -f docker-compose.yml ps
```

## Fehler eingrenzen

- **Bind source path does not exist** – Die fünf Ordner und eingebundenen Freigaben prüfen, besonders `/volume2`.
- **Permission denied** – UID, GID, DSM-Berechtigungen, Vererbung und Zugriffe auf übergeordnete Ordner prüfen. Für die Archivablage muss das Dateisystem Hardlinks innerhalb des Archivordners unterstützen.
- **Port belegt oder IP nicht verfügbar** – Host-IP und veröffentlichten Port prüfen. Die interne 8443 unverändert lassen.
- **Host abgelehnt oder Zertifikat passt nicht** – Aufrufadresse mit `IBS_HOSTNAMES` abgleichen, Projekt mit geänderter YAML neu bereitstellen und Fingerabdruck erneut prüfen.
- **Unbekannte Compose-Option** – Container Manager aktualisieren und die Compose-Version prüfen. Die Vorlage wurde mit Docker Compose 2.39.4 validiert.
- **Aktualisierung** – Das Image ist per Digest festgelegt. Für einen Versionswechsel Tag und zugehörigen Digest zusammen ersetzen. Vorab Archivkopie und Wiederherstellung testen. Niemals zwei Instanzen gleichzeitig mit denselben Datenordnern betreiben.
