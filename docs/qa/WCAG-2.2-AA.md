# Mobile Backup – Prüfung auf WCAG 2.2 AA

26.12.2026 · IBS-015 / IBS-027 · Arbeitsstand der React-Weboberfläche

## Nachprüfung nach Umsetzung der Korrekturen

**Keine automatisch erkannten Verstöße in 19 geprüften Zuständen. Eine vollständige AA-Konformität ist weiterhin offen.** Getestet wurden die 17 unten aufgeführten Zustände sowie Mitteilungen und die Dateiauswahl im Wiederherstellungsdialog. Chrome 159, axe-core 4.14.1 mit denselben Tags, Windows, Python 3.14.11 mit pi-heif aus requirements-dev.lock. Simulierte Google-Anmeldung und synthetischer Testimport. Der unveränderte frühere Befund folgt zur Nachvollziehbarkeit.

- 2.2.2 – In einer separaten Prüfung lief ein verlangsamter Testjob bei angehaltener Anzeige weiter. Nach Fortsetzung war das Ergebnis sichtbar.
- 2.2.1 – Bei verkürzten Testfristen von 123 Sekunden erschienen beide Warnungen. Verlängern funktionierte für die Sitzung sowie den lokalen Google-Vorgang. Der externe Anbieter vergibt eigene Fristen. Dessen Verhalten bleibt ungeprüft.
- 2.4.3 – Nach Escape liegt der Fokus auf der auslösenden Bildkachel oder dem Wiederherstellen-Button. Tab erreicht nach der Bildvorschau die folgende Kachel.
- 4.1.3 – Live-Regionen für Ergebnisse und Vergleich vorhanden. Ansage mit Screenreader noch ausstehend.
- 1.4.3 – Die erzwungenen Farben lösen keinen automatischen Verstoß mehr aus. Axe markiert Kontrast des Markennamens in der Emulation und SVG-Prozentwert in der Speicheranzeige für manuelle Kontrolle.
- 1.2 – Im MP4-Test wurde eine aktive WebVTT-Einblendung nachgewiesen. Inhaltliche Barrierefreiheit beliebiger Nutzerdateien ist nicht gesichert.
- 320 CSS-Pixel, Textabstände und doppelte Root-Schriftgröße ohne horizontale Seitenüberbreite. Internes Scrollen im gefüllten Passwortfeld wie zuvor.

Testbelege: tests/e2e_ui.py, tests/test_access.py, tests/test_gdrive.py, tests/test_backup.py und [Offline-Ansichten](../screenshots/GUI.html). Die zusätzlichen axe- und Zeitprüfungen liefen lokal mit temporärer Instrumentierung. Keine dauerhafte automatische WCAG-Prüfung in CI.

## Erstprüfung vor den Änderungen

**Ergebnis – AA nicht nachgewiesen.** Die automatische Aktualisierung und die Zeitlimits sind offene Konformitätsprobleme. Die Tastaturnavigation verliert nach der Vorschau die Position. Keine Konformitätserklärung für die Anwendung oder komplette Nutzerprozesse.

## Befunde mit Nachtest

| Priorität | Kriterium | Beleg und Auswirkung | Abnahme nach Korrektur |
|---|---|---|---|
| Hoch | [2.2.2 Pause, Stop, Hide (A)](https://www.w3.org/TR/WCAG22/#pause-stop-hide) | App.tsx, Main aktualisiert die Kontodaten alle vier Sekunden neben anderen Inhalten. Für die automatischen Statuswechsel gibt es keine Pause oder Frequenzwahl. Eine zwingende Abhängigkeit von Live-Anzeige ist nicht ersichtlich. | Anzeige pausieren, Sicherung abschließen lassen, stabilen Inhalt prüfen, Anzeige fortsetzen und aktuellen Stand erhalten. Hintergrundjobs laufen weiter. |
| Hoch | [2.2.1 Timing Adjustable (A)](https://www.w3.org/TR/WCAG22/#timing-adjustable) | service.py setzt Sitzung auf 8 Stunden und Google-Vorgang auf 600 Sekunden. In der GUI fehlen rechtzeitige Warnung und Verlängerung. Quellcodebefund, Zeitablauf nicht abgewartet. Eine Ausnahme für den jeweiligen Vorgang ist nicht belegt. | Mit Testuhr den Ablauf nachstellen. Sichere Verlängerung oder erneute Anmeldung ohne Verlust der Eingaben vorsehen. Externe Fristen und begründete Ausnahmen getrennt dokumentieren. |
| Hoch | [2.4.3 Focus Order (A)](https://www.w3.org/TR/WCAG22/#focus-order) | Archiv → Galerie → Bild fokussieren → Enter → Escape. Dokumentfokus auf BODY, drei weitere Tab-Eingaben ergaben BODY, Sprunglink, Produktlogo. Für das nächste Bild muss die Navigation erneut durchlaufen werden. | Bei Escape und Schließen zum auslösenden Element zurückkehren. Tab erreicht die nächste Kachel. Bei entferntem Element einen logischen Ersatz fokussieren. |
| Mittel | [4.1.3 Status Messages (AA)](https://www.w3.org/TR/WCAG22/#status-messages) | Laufende Aufträge haben role=status. Bei Abschluss entfällt dieser Bereich. Ergebnis und Prüfzeit erscheinen statisch in der Karte. Auch Vergleichszahlen erscheinen ohne Live-Region. Risiko aus Code-Review, tatsächliche Ansage offen. | NVDA-Test für Erfolg, Teilstand, Fehler und Vergleich. Einmalige Ansage mit Quelle, keine erneute Ansage bei unverändertem Polling. |
| Prüfen | [1.4.3 Contrast (AA)](https://www.w3.org/TR/WCAG22/#contrast-minimum) | Nur bei emuliertem forced-colors meldete axe drei Navigationselemente. Farbe bei erzwungenen Systemfarben am realen Bildschirm gegenprüfen, vorerst kein bestätigter Kontrastverstoß. | Windows-Kontrastdesigns hell und dunkel mit normaler, aktiver und fokussierter Navigation testen. |
| Prüfen | [1.2 Medien](https://www.w3.org/TR/WCAG22/#time-based-media) | axe verlangt manuelle Prüfung von video-caption. Das synthetische Video enthält keine Sprache. Der Player hat keine eigene Zuordnung von Untertitelspuren. | Anwendbarkeit für private Inhalte klären. Mit Sprachvideo, Untertiteln, Audiodeskription und Stummvideo testen. |

## Testprotokoll

Windows, Chrome 159.0.8154.113, Playwright, lokaler HTTPS-Testdienst mit synthetischem Import und simuliertem Google. Keine echten Konten. Der Testprozess nutzte wegen fehlendem pi-heif auf Python 3.15 ersatzweise pillow-heif. Beim Schließen von Verbindungen protokollierte Windows vereinzelt WinError 10054. Der Browserablauf endete mit Exitcode 0.

Temporäre Instrumentierung von tests/e2e_ui.py mit axe-core 4.14.1 (npm, SHA512 FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ==). Keine Laufzeitabhängigkeit. Pro Zustand nach dem Laden im jeweiligen Dokument ausgeführt:

```js
await axe.run(document, {runOnly: {type: "tag", values:
  ["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}})
```

| Zustand | Bestandene axe-Regeln | Auffälligkeit |
|---|---:|---|
| Ersteinrichtung | 13 | – |
| Recovery-Key | 12 | – |
| Quellen | 22 | – |
| Übersicht, eine Quelle | 21 | – |
| Archiv | 23 | – |
| Galerie | 23 | – |
| Bilddialog | 16 | – |
| Videodialog | 16 | Untertitel manuell prüfen |
| Google-Rückgabeformular | 25 | – |
| Übersicht, zwei Quellen | 21 | – |
| Dunkle Übersicht | 20 | – |
| Übersicht 390 px | 20 | – |
| Übersicht 320 px | 19 | – |
| Vergleich | 27 | – |
| Vergleich mit erzwungenen Systemfarben | 26 | 1 Regel mit 3 Treffern, weitere Kontrastprüfung offen |
| Anmeldung | 14 | – |
| Anmeldefehler | 16 | – |

Regelzahlen variieren je DOM und sind keine WCAG-Punktzahl. Desktop 1200 × 850 CSS-Pixel. Zusätzlich alle 17 Zustände bei 320 CSS-Pixeln auf horizontales Seiten-Overflow und ausgewählte Elemente auf internes Overflow geprüft. Jeweils Standard, separat Textabstände nach 1.4.12 und separat 30 statt 15 px Root-Schrift. Keine horizontale Seitenüberbreite. Bei 200 % Root-Schrift war das gefüllte Passwortfeld intern scrollbar. Das belegt allein keinen Verlust von Funktion oder Inhalt. Echter Browserzoom, Textabschneiden und Überlappungen bleiben visuell nachzuprüfen.

Der Sprunglink fokussierte main. Enter öffnete den Bilddialog und Escape schloss ihn. Bytegleicher HEIC-Download und Video-Seek mit Range waren möglich. Die Fehlanmeldung erzeugte eine Meldung mit role=alert.

## Grenzen

Stichprobe gemäß [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Offen sind insbesondere vollständige Tastaturabläufe, Fokusverdeckung, Textalternativen für variable Medien, Screenreader unter Windows und iOS, tatsächlicher Zoom bis 400 %, Hoch- und Querformat auf Touch-Geräten, Zielgrößen inklusive Ausnahmen, lange Namen, alle Fehlerpfade, Viewer-Rechte, Mehrsprachigkeit und externe Anmeldung. Die statische Screenshot-Galerie ist nicht Prüfgegenstand. Nach Korrekturen die vollständigen Prozesse einschließlich Authentifizierung und Wiederherstellung erneut prüfen.
