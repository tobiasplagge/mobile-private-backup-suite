# Google Drive verbinden
**Stand: nur gegen ein simuliertes Google getestet.** Für den ersten Versuch ein separates Google-Konto mit Testdaten verwenden.

## Einmalig in der Google Cloud Console
Die Menünamen können abweichen.
1. Neues Projekt anlegen und die **Google Drive API** aktivieren.
2. OAuth-Zustimmungsbildschirm einrichten (Nutzertyp „Extern“).
3. **Vor der ersten Anmeldung** den Veröffentlichungsstatus von „Testing“ auf „In production“ stellen. Bei „Extern“ + „Testing“ läuft die Anmeldung laut Google nach 7 Tagen ab. Ohne Googles Prüfung erscheint beim Anmelden eine Warnung „App nicht verifiziert“.
4. OAuth-Client vom Typ **Desktop-App** anlegen; Client-ID und Client-Secret notieren.

## In der GUI
1. „Google Drive verbinden“: Name, Client-ID, Client-Secret eingeben, „Weiter“.
2. „Bei Google anmelden“ öffnen und nur den Lesezugriff erlauben.
3. Der Browser meldet „Seite nicht erreichbar“. Die ganze Adresse aus der Adresszeile kopieren und in der GUI einfügen.

Die erste Sicherung startet sofort, danach täglich. Widerrufen: im Google-Konto unter den Drittanbieter-Zugriffen.

## Was gesichert wird
„Meine Ablage“ inklusive Papierkorb. Google Docs, Tabellen, Präsentationen und Zeichnungen als DOCX/XLSX/PPTX/PNG (bis 10 MB je Export). **Nicht:** „Für mich freigegeben“, geteilte Ablagen, Formulare, Sites, Verknüpfungen (werden je Stand aufgelistet), Kommentare, Googles alte Versionen und Google Fotos.
