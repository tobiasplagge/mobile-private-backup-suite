# ADR-0006 – Anzeige, Wiederherstellung und Zeitlimits

26.12.2026 · IBS-014/015/016/027 · Implementiert, Review vor Freigabe offen.

Fortschritt ist ein flüchtiger Zähler pro laufendem Job und Konto. Die API gibt ihn nur zusammen mit sichtbaren Konten aus. Verarbeitete Bytes sind keine Netzwerkrate. Die grafische Kapazität zeigt nur Administratoren die Dateisystemwerte am Archivpfad. Die Zeitachse verwendet logische Dateigrößen aus bestehenden Manifesten. Keine neue dauerhafte Datenstruktur.

Der Assistent nutzt bestehende autorisierte Download- und ZIP-Routen. Der Export ist unverschlüsselt, ohne Rückschreiben in die Cloud. ZIP enthält Dateien einschließlich Unterordnerpfaden, leere Ordner und Dateisystem-Metadaten sind nicht vollständig rekonstruierbar. WebVTT-Dateien im selben Stand bis 2 MiB werden beim Abspielen angeboten. Namen nach dem Muster clip.mp4.vtt oder clip.vtt. Keine Veränderung der Originale.

Zwei Minuten vor Fristablauf kann der Benutzer eine gültige Sitzung um die reguläre Laufzeit ab jetzt verlängern. POST erfordert gültige Sitzung und CSRF. Der lokale Google-Vorgang verlangt zusätzlich Adminrechte und Bindung an die initiierende Sitzung. Externe Tokenfristen bleiben unverändert. Kein automatisches Verlängern durch Polling. Vor Freigabe prüfen, ob eine zusätzliche absolute Maximaldauer mit barrierefreier Wiederanmeldung erforderlich ist.

Tests und Restpunkte siehe [Prüfbericht](../qa/WCAG-2.2-AA.md).
