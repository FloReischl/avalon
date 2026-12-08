# Backend starten

Die Datei `~/.avalon/config.yaml` enthält die verbindliche Backend-Adresse:

```yaml
hosting:
  host: 192.168.178.60
  port: 8095
```

`host` und `port` sind Pflichtfelder. Verwende eine IP-Adresse des Rechners und einen Port zwischen 1 und 65535. Die allgemeine Vorlage liegt unter `deploy/blueprints/user/config.yaml`; ihre Werte müssen zur jeweiligen Installation passen. Die Datei enthält weitere erforderliche Einstellungen und kann nicht auf den oben gezeigten Ausschnitt reduziert werden.

Starte das Backend im Projektverzeichnis separat vor der Tauri-Anwendung:

```bash
scripts/others/start-backend.sh
```

Das Skript verwendet die Python-Umgebung `.venv` des Projekts und startet Uvicorn mit Reload. Das Backend und Tauri lesen beim jeweiligen Start die Hosting-Konfiguration. Fehlt die Datei oder ist die Hosting-Konfiguration ungültig, schlägt der Start fehl. Ein belegter Port führt ebenfalls zu einem Startfehler; der Prozess auf dem Port wird nicht beendet.

Nach einer Änderung von Host oder Port müssen Backend und Tauri neu gestartet werden. Tauri prüft beim Start einmalig, ob das Backend erreichbar ist, und stellt die Adresse den Vue-Fenstern bereit.
