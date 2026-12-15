# Frühzeitige Sprachausgabe im Avatar-Dialog

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Die Antwort des Agenten soll im Avatar-Dialog hörbar beginnen, während das Sprachmodell noch Text erzeugen kann. Sobald ein vollständiger Textabschnitt vorliegt, beginnt dessen Synthese. Sobald der erste vollständige Audio-Chunk dieses Abschnitts empfangen und dekodiert ist, beginnt die Wiedergabe. Textgenerierung, Synthese und Wiedergabe dürfen sich zeitlich überlappen.

Dies gilt für gesprochene Antworten auf Dialogzüge, unabhängig davon, ob der Dialog im ChatWindow oder am Avatar gestartet wurde. Der Text erscheint weiterhin fortlaufend im zugehörigen Chat und wird wie bisher gespeichert. Begrüßung und anderweitig an den Avatar übergebene Sprachausgaben behalten ihr bisheriges Verhalten.

Diese Spezifikation ergänzt `11-tts-streaming.md` um die Verarbeitung während der Textgenerierung im Avatar-Dialog. Sie ändert weder dessen bestehende API-Verträge noch das Vorlesen von Chat-Nachrichten. Die ältere Spezifikation bleibt unverändert.

## Textabschnitte

- Der Avatar erhält die neu erzeugten Textstücke des aktuellen Dialogzugs in ihrer ursprünglichen Reihenfolge, ohne das Ende des Textstreams abzuwarten. Die bestehende Verarbeitung für Anzeige und Speicherung bleibt erhalten.
- Ein Puffer sammelt die noch nicht zur Synthese übergebenen Textstücke. Ein Abschnitt endet bei `.`, `!` oder `?`, wenn darauf ein Leerraum folgt; unmittelbar folgende schließende Anführungszeichen oder Klammern gehören zum Abschnitt. Ein Zeilenumbruch ist ebenfalls eine Abschnittsgrenze. Grenzen dürfen über mehrere Textstücke verteilt eintreffen.
- Führender und abschließender Leerraum eines Abschnitts wird entfernt. Leere Abschnitte werden nicht zur Synthese geschickt. Ist der Textstream regulär beendet, wird ein verbleibender nicht leerer Rest einmalig übergeben, auch ohne Satzzeichen.
- Die Abschnittserkennung behandelt die Zeichenfolge nach diesen Regeln; sie verspricht keine linguistische Erkennung von Abkürzungen oder Dezimalzahlen. Der Originaltext im Chat wird durch die Segmentierung nicht verändert.
- Die Abschnitte werden genau einmal und in Textreihenfolge verarbeitet. Die Stimme wird wie beim bisherigen Avatar-Dialog für den Agentenkontext der Antwort ausgewählt.

## Synthese und Wiedergabe

- Der Avatar verwendet `POST /api/v1/tts/streaming` und den bestehenden Vertrag für vollständige WAV-Chunks und Playback-IDs. Ein Abschnitt wird zur Synthese übergeben, sobald er fertig ist und die vorherige Synthese die Ressource freigegeben hat. Die Textgenerierung wartet nicht auf die Synthese.
- Der TTS-Dienst erlaubt nur eine aktive Synthese. Ausstehende Abschnitte werden daher in Reihenfolge verarbeitet; parallele TTS-Anfragen für denselben Dialogzug sind ausgeschlossen. Die vorhandene Behandlung von belegter Synthese und Fehlern bleibt maßgeblich; es werden keine neuen Wiederholungen eingeführt.
- Jeder vollständig empfangene Audio-Chunk wird an die vorhandene Streaming-Wiedergabe übergeben. Die Wiedergabe wartet weder auf das Ende des aktuellen TTS-Streams noch auf das Ende der Textgenerierung oder aller folgenden Abschnitte. Sie erhält die Reihenfolge der Chunks und Abschnitte. Bei noch nicht verfügbarem Audio darf eine hörbare Pause entstehen; nach Eintreffen wird automatisch fortgesetzt.
- Jede erhaltene Playback-ID wird dem bestehenden Vertrag entsprechend freigegeben. Abschlussmeldungen und verspätete Ereignisse eines alten Abschnitts oder Dialogzugs dürfen weder eine neuere Wiedergabe freigeben noch ihren Zustand verändern. Die nächste Synthese beginnt erst, wenn die vorherige Syntheseressource frei ist.
- Der Dialogzug bleibt bis zum Abschluss der Textgenerierung und der zugehörigen Wiedergabe aktiv. `completeAudioCallTurn` und das erneute Lauschen erfolgen erst, wenn die Ausgabe beendet oder vom Nutzer gestoppt wurde und die Textgenerierung abgeschlossen ist.

## Zustände, Stopp und Fehler

- Während Audio tatsächlich abgespielt wird, zeigt der Avatar den bestehenden Sprechzustand. Beim Warten auf Text oder Audio zeigt er den bestehenden Denkzustand. Erst nach Abschluss des Dialogzugs zeigt er wieder den Hörzustand.
- Während der hörbaren Ausgabe stoppt die bestehende Stoppfunktion die Wiedergabe, bricht laufende TTS-Arbeit nach Möglichkeit ab und verwirft vorgemerkte sowie später eintreffende Textabschnitte dieses Dialogzugs für die Sprachausgabe. Die Textgenerierung darf regulär zu Ende laufen; ihr Text bleibt sichtbar und wird wie bisher gespeichert. Nach ihrem Abschluss kann der nächste Dialogzug beginnen.
- Wird der Dialog beendet oder das Fenster geschlossen, werden Audioausgabe und laufende TTS-Anfrage abgebrochen, vorgemerkte Abschnitte verworfen und Ressourcen freigegeben. Späte Ergebnisse dürfen keine Wiedergabe neu starten. Der bestehende Vertrag für den Abbruch der Textgenerierung bleibt bestehen.
- Bei einem TTS-Fehler werden keine weiteren Abschnitte dieses Dialogzugs synthetisiert. Bereits empfangenes Audio darf entsprechend `11-tts-streaming.md` zu Ende spielen; der Fehler wird mit technischem Kontext protokolliert und als TTS-Fehler erkennbar gemacht. Ein Nutzerabbruch ist kein Fehler. Die Textgenerierung und Speicherung bleiben unabhängig davon bestehen.
- Endet die Textgenerierung mit Fehler, werden noch nicht zur Synthese übergebene Abschnitte verworfen; bereits empfangenes Audio darf zu Ende spielen. Der bestehende Fehler für den Dialogzug bleibt erkennbar. Ressourcen werden auch in diesem Fall freigegeben.

## Akzeptanz und Prüfung

- Ein Test hält die Textgenerierung nach einem vollständigen ersten Satz offen und weist nach, dass dessen TTS-Anfrage bereits begonnen hat. Ein weiterer hält den TTS-Stream offen und weist nach, dass der erste vollständige Audio-Chunk bereits zur Wiedergabe eingeplant wurde.
- Tests prüfen über Textstückgrenzen verteilte Satzgrenzen, mehrere Sätze in einem Stück, Zeilenumbrüche, leere Abschnitte und den letzten Rest ohne Satzzeichen. Anzeige und gespeicherter Antworttext bleiben unverändert.
- Tests prüfen Reihenfolge und einmalige Ausgabe mehrerer Abschnitte und Audio-Chunks, die serialisierte Nutzung der TTS-Ressource und die Freigabe der jeweiligen Playback-ID. Ein neuer Dialogzug beginnt nicht vor dem Abschluss der vorherigen Textgenerierung und Ausgabe.
- Tests prüfen Stopp während laufender Generierung und Synthese, Dialogende, verspätete Ergebnisse sowie Synthese- und Textstreamfehler. Sie prüfen, dass keine verworfenen Abschnitte später abgespielt werden und keine TTS-Ressource dauerhaft belegt bleibt.
- Ein manueller HITL-Test gegen reale Integrationen prüft eine längere Antwort hörbar auf frühen Beginn, Reihenfolge, Verständlichkeit, Pausen und Stopp. Flo führt den Test und die Abnahme durch. Zum Vergleich wird die Zeit vom Ende der Nutzersprache bis zum ersten hörbaren Agenten-Audio vor und nach der Änderung unter vergleichbaren Bedingungen erfasst; ein konkreter Zeitgewinn wird nicht vorausgesetzt.

## Nicht im Umfang

- Änderungen an Modell, Stimme, Aufnahme, Spracherkennung oder Stilleerkennung.
- Ein neuer TTS- oder Chat-API-Vertrag, ein neuer Container oder parallele TTS-Synthesen.
- Änderungen am Vorlesen bestehender Chat-Nachrichten, an der Begrüßung oder an extern übergebener Sprachausgabe.
