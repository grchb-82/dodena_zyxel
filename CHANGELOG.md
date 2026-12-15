## 0.2.7

- Recover from transient SSH transport errors by replaying a complete known read-only command batch once on a newly verified session.
- Renew SSH sessions after 25 minutes and retain synchronized sessions after ordinary CLI command rejections.
- Discard mixed-session traffic samples and reset rate baselines at SSH session boundaries.
- Use the current Home Assistant device registry collection and ScannerEntity import; ignore malformed registry identifiers during name resolution.
- Add five AP connection-health sensors and a central transport-error counter.

## 0.2.6

- Added persistent first-detection sensors with device name, timestamp, MAC address, initial IPv4 address and access point.
- Added rolling 24-hour and 7-day discovery counts.
- Excluded previously registered trackers from new-device detection even when missing from the saved inventory.
- Updated the reported diagnostics version.

## 0.2.5

- Marketplace-ready repository structure; dashboard assets bundled with integration and copied at startup.
- Existing dashboard URLs, monitoring, entity IDs and branding retained.
- Removed installation-specific defaults and replaced identifying test examples.

# Changelog – DODENA Zyxel

## 0.2.4 – WLAN-Detailgeräte
- Neun neue native Diagnose-Sensoren an vorhandenen Detailgeräten; keine neuen SSH-Befehle. IPv6 noch nicht verifiziert.
- Optionale kompakte Textsensoren, dynamische Volumeneinheiten im zentralen Dashboard, präzisere numerische Anzeige bei unveränderten Statistik-Einheiten.
- 86 lokale Python-Tests und Dashboard-Tests; kein Live-HA-Test.

## 0.2.3 – WLAN-Client-Traffic und Tracker-Gruppierung
- Separate Tracker-Gerätegruppe unter der Zentrale, ohne Änderung bestehender Tracker-IDs.
- MAC-basierte native Detailgeräte mit sechs Traffic-/PHY-Sensoren, persistente Summen und Schutz vor Zählerreset, Mehrfachsichtung und Roaming.
- Zwei zusätzliche lesende SSH-Befehle, optional deaktivierbar; neue modulare Traffic-Dashboard-Ansicht mit Link zum Gerät.
- DNS, SSH-Kern, AP-Gerätezuordnung, ursprüngliche Historien und Branding unverändert.
- 80 lokale Python-Tests und Dashboard-Tests, kein Live-HA-Test.

## 0.2.2 – Namensauflösung und manuelle Aktualisierung
- Erweiterter Filter für automatisch erzeugte MAC-basierte Namen, Schutz vor eigenen Registry-Referenzen und Fallback bei Registry-Fehlern.
- Dynamische Tracker-Namenseigenschaft und unmittelbare Veröffentlichung der DNS-Ergebnisse über die vorhandene gemeinsame Schnittstelle.
- Zentraler Button „Gerätenamen aktualisieren“, vier Diagnose-Sensoren, Name-/DNS-Attribute je Tracker. Letzte bekannte IP im bestehenden Cache, keine DNS-Abfrage alter Offline-IP-Adressen.
- Schutz vor veralteten Antworten bei IP-Wechsel, mehrfacher manueller Ausführung und Cache-Speicherfehlern. Vorhandene Namen, IDs, Statistiken und Benutzereinstellungen bleiben erhalten.
- 64 lokale Python-Tests (48 bisherige einschließlich erweiterter Sensorvertragsprüfung, 16 neue); vorhandene JavaScript-Tests bestanden. Keine Live-HA- oder Router-Prüfung. SSH, Parser, AP-Gerätezuordnung, Historien, Dashboard-Dateien und alle Branding-Dateien unverändert.

## 0.2.1 – Namensauflösung
- Optionaler lokaler PTR-DNS-Server mit System-DNS-Fallback und begrenzten Abfragen.
- Konfigurierbare Cache- und Wiederholungsintervalle, Filter für generische Hostnamen.
- Persistenter DNS-Namenscache anhand MAC und IP, ohne Überschreiben manueller Namen.
- DNS-Server aus Diagnoseexport ausgeschlossen; übrige Kernmodule und Dashboard unverändert.
- 48 lokale Python-Tests; bestehender JS-Dashboard-Test bestanden. Kein Live-Test am Router.

## 0.2.0 – Stabilitätsrelease (lokal geprüft)
- AP- und zentrale Optionen mit unveränderten Standardwerten; sichere Reconfiguration gleicher Hardware.
- Begrenzter Fehler-Backoff, serialisiertes SSH-Schließen und Diagnoseexport ohne Netzwerkidentifikatoren oder Zugangsdaten.
- Eingeschränkte Recorder-Aufzeichnung umfangreicher redundanter Attribute; Rohwerte und persistente Historien bleiben.
- Validierung geladener Historien, modularer AP-Karten- und Client-Such-/Sortiercode, Klassifizierung aus der Karte.
- HACS-Mindestversion 2026.11.0; CI-Vorlage; keine öffentliche Veröffentlichung oder Live-Zertifizierung.

## 0.1.9
WLAN-Qualitätsüberwachung und persistente Roaming-Historie.

## 0.1.8
Bekannte/unbekannte Geräte, Erst-/Letzterkennung und Ereignisse.

## 0.1.7
Namensauflösung und zentrale Dashboard-Karte inklusive SSIDs.

## 0.1.6
Einmalige Aktivierung integrationsseitig deaktivierter Tracker.

## 0.1.5
Modularisierung, kompakte Einheiten, Tracker im normalen Entitätsbereich.

## 0.1.4
Dynamische Client-Gerätezuordnung zu APs, zentrale Tracker.

## 0.1.3
Eigenständiger zentraler Konfigurationseintrag.

## 0.1.2
Netzwerkstatistik, SSIDs, zentrale Verwaltung und DODENA-Bildmarke.

## 0.1.1
Thread-sichere Tracker-Erstellung.

## 0.1.0
Grundintegration mit lokalem SSH, Multi-AP, AP-Sensoren und WLAN-Clients.
