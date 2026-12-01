# DODENA Zyxel 0.2.5

Lokale, lesende Multi-AP-Integration für Zyxel NWA50AX im Nebula-Base-Modus. Home Assistant Core 2026.11 oder neuer. Keine Cloud-API erforderlich. Keine offizielle Zyxel-Integration.

## Installation über Marketplace

1. Repository: [grchb-82/dodena_zyxel](https://github.com/grchb-82/dodena_zyxel). Unter Einstellungen → Marketplace → Benutzerdefinierte Repositories die Repository-URL als Integration hinzufügen (GitHub-Verbindung erforderlich).
2. DODENA Zyxel herunterladen und Home Assistant neu starten.
3. Unter Einstellungen → Geräte & Dienste → Integration hinzufügen → DODENA Zyxel jeden AP einmal hinzufügen. SSH-Fingerabdruck vor Bestätigung überprüfen. Die Zentrale wird automatisch angelegt.

Bestehende Konfigurationseinträge und Entitäten bleiben beim Update erhalten. Vor dem Update ein Backup erstellen. Keine Neueinrichtung erforderlich, sofern das Live-Update erfolgreich ist.

## Dashboard

Die mitgelieferten JavaScript-Dateien und das Icon werden beim Laden der Integration automatisch nach `www/dodena_zyxel/` kopiert. Bestehende Ressourcen-URLs bleiben gültig. Ressourcen bei Erstinstallation manuell als JavaScript-Modul hinzufügen (bei Updates vorhandene URLs ersetzen, nicht duplizieren):

- `/local/dodena_zyxel/dodena-zyxel-network-card.js?v=0.2.5`
- `/local/dodena_zyxel/dodena-zyxel-ap-card.js?v=0.2.5`

```yaml
type: custom:dodena-zyxel-network-card
```

```yaml
type: custom:dodena-zyxel-ap-card
ap: Zyxel AP
```

`ap` akzeptiert auch Seriennummer oder Konfigurationseintrags-ID. Beide Karten benötigen den zentralen WLAN-Clients-Sensor. Browser nach Update neu laden.

## Manuelle Installation

Den Ordner `custom_components/dodena_zyxel` vollständig nach `/config/custom_components/` kopieren. `ha core check` und Neustart. Dashboard-Dateien werden automatisch bereitgestellt. Keine zusätzlichen Abhängigkeiten für die Karten.

## Funktionen und Grenzen

Multi-AP-Monitoring, DNS-Namensauflösung, Anwesenheit, bekannte/unbekannte Clients, Roaming-Historie, Signalqualität, AP- und Client-Traffic, native Detailgeräte und Langzeitstatistik. Traffic-Zähler werden als Bytes interpretiert; eine explizite Herstellerbestätigung fehlt. Messlücken und Roaming können zu fehlenden Datenmengen führen. IPv6 und aktive WLAN-Verwaltung sind nicht implementiert. Die Daten erfassen auch lokalen WLAN-Verkehr. Nur lokal getestete HA-Stubs, kein bestätigter Marketplace-Live-Test.

[Änderungsprotokoll](CHANGELOG.md) · [Historische Dokumentation](docs/versions.md) · [English](docs/README.en.md)

## Lizenz

MIT – siehe [LICENSE](LICENSE).
