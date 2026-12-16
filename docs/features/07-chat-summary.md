# Chat Summary

Status: Entwurf zur Freigabe

## Ziel und Umfang

Chats erhalten eine Zusammenfassung als Grundlage für eine spätere `recall`-MCP-Capability und Langzeitgedächtnisse. Dieser CR umfasst ausschließlich die Chat Summary; `recall` und Langzeitgedächtnisse sind nicht Bestandteil.

## System-Task

- Tasks erhalten neben `Prompt` und `Workflow` den Typ `System`. System-Tasks werden ausschließlich von Avalon angelegt und verwaltet. Über die API dürfen sie weder bearbeitet noch gelöscht, aber manuell ausgeführt werden.
- In der UI werden System-Tasks schreibgeschützt angezeigt; ausschließlich „Jetzt ausführen“ ist aktiviert.
- Avalon legt den Summary-System-Task beim Start an, falls er noch nicht existiert. Er läuft täglich um 04:00 Uhr in der konfigurierten Zeitzone des Task Schedulers. Eine abweichende gespeicherte Konfiguration wird beim Neustart nicht automatisch zurückgesetzt.
- Der Task verarbeitet alle als dirty markierten Chats nacheinander. Schlägt die Verarbeitung eines Chats fehl, bleibt dieser dirty, der Fehler wird mit Chat-Titel und Chat-ID protokolliert und die übrigen Chats werden weiterverarbeitet. Falls mindestens ein Chat fehlschlägt, gilt der gesamte Task als fehlgeschlagen.

## Daten und Änderungen an Chats

- Die Tabelle `chats` erhält `summary` und `is_summary_dirty`. Bestehende Chats werden bei der Migration einmalig als dirty markiert und beim nächsten Task-Lauf berücksichtigt.
- Neue Chats sind zunächst nicht dirty. Das Erzeugen, Ändern oder Löschen einer Nachricht mit Rolle `user` oder `agent` sowie eine Änderung des Chat-Titels markieren den Chat als dirty. Nachrichten anderer Rollen werden nicht berücksichtigt und ihre Änderungen markieren den Chat nicht als dirty.
- Hat ein Chat keine Nachrichten mit Rolle `user` oder `agent`, erhält er eine leere Summary und wird als sauber markiert.
- Kommen während der Zusammenfassung neue Nachrichten hinzu, wird die erzeugte Summary gespeichert. Der Chat bleibt dirty und wird beim nächsten Lauf erneut zusammengefasst. Dasselbe gilt für sonstige während der Verarbeitung eintretende Änderungen, die den Chat dirty markieren.

## Zusammenfassung

- Für alle LLM-Aufrufe wird das in der Konfiguration festgelegte `default`-Modell verwendet, unabhängig vom aktuell aktiven Modell. Für jeden Aufruf gilt `think=false`; `model_name` und `num_ctx` stammen aus der Default-Modellkonfiguration.
- Pro Chat werden alle Nachrichten mit Rolle `user` oder `agent` chronologisch vom ältesten zum neuesten verarbeitet. Jede Nachricht wird als XML-Element mit Rolle und Inhalt dargestellt: `<message><role>user oder agent</role><content><![CDATA[message.content]]></content></message>`.
- Die Grenze für einen Zusammenfassungsabschnitt beträgt näherungsweise `num_ctx × 2` Zeichen, gezählt über die Message-Elemente. Wird die Grenze überschritten, wird eine Zwischenzusammenfassung erzeugt; am Ende werden verbleibende Nachrichten zusammengefasst.
- Ist eine einzelne Nachricht zu lang, wird sie zunächst an Absatzgrenzen geteilt. Ist ein Absatz länger als die Grenze, wird er an Punkten geteilt. Ein Satz, der selbst länger als die Grenze ist, wird nicht weiter geteilt; dieses Risiko wird akzeptiert.
- Der Prompt enthält den Chat-Titel als Kontext und weist das Modell an, den Titel nicht in die Zusammenfassung aufzunehmen. Neuere Nachrichten haben bei widersprüchlichen Informationen Vorrang. Die Zusammenfassung ist auf Deutsch und füllwörterfrei für die Verarbeitung durch LLMs formuliert.
- Entstehen mehrere Zwischenzusammenfassungen, werden sie ohne weiteren LLM-Aufruf direkt in chronologischer Reihenfolge aneinandergehängt.
- Aus der final zusammengeführten Summary erzeugt ein weiterer LLM-Aufruf maximal zehn deutsche Tags als JSON-Array. Dieses wird mit `\n\nTags: {tags}` an die Summary angehängt. Eine leere Summary für einen Chat ohne relevante Nachrichten erhält keine Tags.

## Akzeptanz und Prüfung

- Migration und Dirty-Markierung für bestehende und neue Chats, relevante Nachrichtenrollen und Titeländerungen prüfen.
- Chronologische Verarbeitung, Aufteilung an Absatz- und Satzgrenzen, Zusammenführung, Tag-Format und die Verwendung des Default-Modells mit `think=false` prüfen.
- Änderungen während der Verarbeitung, leere Chats und Fehler einzelner Chats einschließlich Fortsetzung und Task-Status prüfen.
- Schreibschutz und manuelle Ausführung von System-Tasks über UI und API sowie Anlage und Zeitplan des Summary-Tasks prüfen.
- Die abschließende Abnahme erfolgt durch Flo.
