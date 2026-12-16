# Chat-Einstellungen für Companion-Calls

Status: retrospektiv zur Implementierung in Commit `4f561f45`; manuelle Abnahme offen

## Ziel und Umfang

Ein Live-Audio-Call wird ausschließlich am Companion gestartet. Sein Chat, Agent, Modell und Think-Modus richten sich nach dem Zustand des geöffneten ChatWindows. Ist das ChatWindow nicht geöffnet, startet der Companion einen neuen Chat mit dem Agenten `default` sowie dem Modell `default` und dessen Think-Standard.

Diese Spezifikation dokumentiert den implementierten Umbau und ergänzt `15-dialog-tts-streaming.md`: Dessen Aussage, dass ein Dialog auch im ChatWindow gestartet werden kann, gilt seit diesem Umbau nicht mehr. Die bestehende Spezifikation bleibt unverändert.

## Start und Zustand

- Der Button „Call Agent“ und der zugehörige lokale Dialogablauf entfallen im ChatWindow. Der Companion besitzt weiterhin den Call-Button und steuert den Dialog.
- Das ChatWindow veröffentlicht seine Auswahl an den Companion: gegebenenfalls die Chat-ID, Agentenschlüssel und Agenten-ID, Modellschlüssel und Think-Modus. Es signalisiert außerdem, ob die Auswahl für einen Call bereit ist. Ein verborgenes oder geschlossenes ChatWindow veröffentlicht keinen aktiven Zustand.
- Bei geöffnetem ChatWindow verwendet der Companion die veröffentlichte Auswahl. Eine noch nicht bereite Auswahl wird nicht als Default behandelt; der Start wird abgebrochen. Für einen bestehenden Chat wird dieser im Companion geladen. Für einen transienten Chat beginnt ein neuer Chat mit dem dort ausgewählten Agenten.
- Vor dem Call-Start wählt der Companion das übernommene Modell im Backend. Er übergibt Chat-ID, Agentenschlüssel und Think-Modus beim Start des Audio-Calls. Ohne geöffnetes ChatWindow wählt er `default`, beginnt einen neuen Chat und übernimmt den vom Backend gemeldeten Think-Standard des Modells.
- Der Agentenkontext der neuen Audio-Unterhaltung wird aus dem gewählten Agenten erstellt. Für die Sprachausgabe verwendet der Companion die übernommene Agenten-ID, sofern vorhanden. Die Companion-Darstellung folgt auch bei einem transienten Chat der Agentenauswahl.

## Transienter Chat und Persistenz

- Wird ein neuer transienter Chat angezeigt oder ausgewählt, verwendet das ChatWindow den konfigurierten Default-Agenten (`default` als Ersatzwert) und setzt das Modell auf `default`. Für den Think-Modus gilt der vom Backend gemeldete Standard des Default-Modells; bei fehlender Think-Unterstützung ist er `null`. Eine spätere Auswahl im transienten Chat gilt für dessen Call oder erste Nachricht.
- Beim Anlegen eines Text- oder Audio-Chats werden der gewählte Agent sowie Modellschlüssel und Think-Modus bereits mit der ersten Nachricht gespeichert. Das gilt auch für eine aufgenommene Sprachnachricht aus dem ChatWindow. `false` bleibt ein expliziter Wert und wird an die Generierung weitergegeben; `null` bedeutet, dass kein expliziter Think-Wert übergeben wird.
- Für bestehende Chats bleiben die gespeicherten Einstellungen die Grundlage für deren Wiederherstellung im ChatWindow. Nach erfolgreichen Antworten werden die verwendeten Modelleinstellungen weiterhin im Chat aktualisiert.
- Ein neu erzeugter Chat für eine geplante Aufgabe erhält den Agenten der Aufgabe sowie den Schlüssel `default` und dessen konfigurierten Think-Standard. Prompt-Aufgaben werden mit dem Default-Modell ausgeführt, auch wenn im Backend ein anderes Modell aktiv ist. Bereits vorhandene Aufgabenchats werden weiterverwendet.

## Prüfung und Abnahme

- Frontend-Tests prüfen die Übergabe der transienten Auswahl an den Companion-Call, darunter Think `false`, und die Übertragung der Call-Parameter. Der entfernte ChatWindow-Button wird nicht mehr getestet.
- Backend-Tests prüfen die Speicherung der Chat-Einstellungen, darunter die Audio-Chat-Erzeugung mit ausgewähltem Agenten, Modell und Think `false`, sowie den Default für neue Aufgabenchats. Bestehende Audio-, Chat-, Modell- und Scheduler-Tests decken die angrenzenden Verträge ab.
- Ein Live-Audio-Call mit realen Integrationen wurde im Rahmen der Implementierung nicht ausgeführt. Die manuelle Prüfung und Abnahme liegen bei Flo.
