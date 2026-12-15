# Parakeet als zusätzliche lokale Spracherkennung

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Avalon erhält NVIDIA Parakeet TDT 0.6B v3 als zweite lokale Speech-to-Text-Implementierung neben dem bestehenden `faster-whisper`-Modell `small`. Flo testet Parakeet im produktiven Audio-Live-Call auf Reaktionszeit und Erkennungsqualität. Für diesen Test wird Parakeet im Code fest als aktiver STT-Service ausgewählt. Faster-whisper bleibt vollständig nutzbar und kann später durch eine Codeänderung wieder aktiviert werden. Eine Konfiguration oder Benutzeroberfläche zur Modellauswahl ist nicht vorgesehen.

Die STT-Pipeline wird auch außerhalb des Live-Calls verwendet. Der fest ausgewählte Service gilt für alle bestehenden Aufrufer dieser gemeinsamen Pipeline; deren bestehende Abläufe und Verträge bleiben erhalten. Ein späterer Ausbau von faster-whisper ist nicht Bestandteil dieser Spezifikation.

## Gemeinsamer STT-Vertrag

- Aus dem von den bestehenden Aufrufern benötigten Verhalten von `FasterWhisperSttService` wird ein gemeinsames Interface abgeleitet. `FasterWhisperSttService` und der neue `NvidiaParakeetSttService` erfüllen diesen Vertrag. Die Aufrufer hängen vom Interface statt von einer konkreten Implementierung ab.
- Der Vertrag umfasst insbesondere Warm-up, Transkription, Call-Aktivität und Freigabe einschließlich des bestehenden asynchronen Aufruf- und Fehlerverhaltens. Er orientiert sich an den tatsächlich verwendeten Signaturen und ergänzt keine spekulativen Fähigkeiten.
- Die bestehende Whisper-Implementierung behält Modell, CPU-/INT8-Konfiguration, deutsche Sprache und Erkennungsverhalten. Das gemeinsame Interface darf ihre Funktion nicht verändern.
- Modellunabhängige Verarbeitung wie Chunking und Transkriptzusammenführung darf nicht vom aktiven konkreten Service abhängen.

## Parakeet und Laufzeitverhalten

- Parakeet TDT 0.6B v3 wird über `onnx-asr` mit einer verfügbaren quantisierten INT8-ONNX-Modellvariante ausschließlich auf der CPU ausgeführt. Die benötigten Abhängigkeiten und das konkrete Modell werden für eine reproduzierbare Installation festgelegt.
- Fehlt das Modell lokal, wird es bei der ersten Nutzung automatisch heruntergeladen. Nachfolgende Nutzungen verwenden die lokal zwischengespeicherten Dateien. Download- und Ladefehler bleiben mit technischem Kontext sichtbar; ein automatischer Wechsel zu Whisper erfolgt nicht.
- Deutsch ist der primäre Anwendungsfall. Die Erkennung englischer Begriffe innerhalb deutscher Sprache wird im Live-Test beurteilt; eine bestimmte Erkennungsqualität oder eine gesonderte Sprachauswahl wird nicht zugesichert.
- Das Warm-up bereitet das Modell für die nachfolgende Transkription vor. Modellladen und blockierende Inferenz blockieren nicht den asyncio-Event-Loop. STT-Inferenzen werden wie bisher serialisiert.
- Der bestehende Lifecycle bleibt erhalten: Lazy Loading, Entladen nach zehn Minuten ohne STT-Nutzung, sofern kein Audio-Call aktiv ist, und Residenthalten während eines aktiven Calls. Die Call-Bereitschaft wartet weiterhin auf LLM- und STT-Warm-up. Ressourcen werden beim Entladen freigegeben.
- Die bestehende Verarbeitung bleibt erhalten: Zehn-Sekunden-Audiofenster mit zwei Sekunden Überlappung und acht Sekunden Schrittweite, nur noch nicht vollständig abgedeckter finaler Rest und deterministische Zusammenführung anhand des exakten normalisierten Wort-Overlaps. Bestehende Timeout-, Abbruch-, Fehler- und Leertranskriptbehandlung einschließlich der Behandlung noch laufender blockierender Inferenz bleiben erhalten.

## Technischer Vergleich und Abnahme

- Ein Integrationstest im bestehenden Integrationstest-Ordner vergleicht beide realen Services auf der CPU mit demselben fest gewählten WAV/TXT-Paar aus `deploy/faster_qwen3_tts/voices`. Der Test verwendet keine Mocks; er folgt den bestehenden Integrationstest-Konventionen und den HITL-Regeln des Projekts.
- Jeder Service erhält vor der eigentlichen Messung einen eigenen vollständigen Warm-up-Aufruf. Dessen Dauer wird separat ausgegeben und nicht in die gemessene Transkriptionsdauer eingerechnet. Anschließend wird dieselbe Aufnahme mit jedem Service transkribiert und die jeweilige Dauer mit einer monotonen Uhr gemessen. Die Ausführung erfolgt nacheinander; die Messwerte sind ein technischer Anhaltspunkt und kein Versprechen für Live-Call-Latenz.
- Der Test gibt Referenztext, beide tatsächlich erkannten Transkripte, Warm-up- und Transkriptionszeiten sowie die jeweilige Word Error Rate (WER) aus. Für die WER werden Referenz und Hypothese einheitlich normalisiert: Kleinschreibung, Entfernen von Satzzeichen und Aufteilen an Leerraum; Umlaute und Ziffern bleiben erhalten. WER ist die Summe der minimalen Wort-Ersetzungen, -Einfügungen und -Löschungen geteilt durch die Anzahl der Referenzwörter.
- Als vorläufiger Qualitätsgrenzwert gilt für beide Transkripte jeweils WER höchstens 50 %; eine Überschreitung lässt den Test fehlschlagen. Der Grenzwert ist eine grobe Prüfung für diese einzelne Aufnahme, kein allgemeiner Qualitätsnachweis und keine Forderung, dass Parakeet Whisper übertreffen muss. Unerwartete Integrationsfehler werden unverändert sichtbar.
- Ergänzende fokussierte Tests prüfen den gemeinsamen Vertrag, die feste Auswahl von Parakeet und die Erhaltung des beschriebenen Lifecycle- und Pipelineverhaltens. Bestehende Tests werden nicht abgeschwächt, um Fehler zu verdecken.
- Flo führt den Live-Test und die finale Abnahme durch. Er beurteilt insbesondere die Zeit bis zur Transkription und die Korrektheit deutscher Sprache einschließlich englischer Begriffe. Ein Geschwindigkeits- oder Qualitätsvorteil wird nicht vorausgesetzt.

## Nicht im Umfang

- Auswahl des STT-Modells über Konfiguration oder Oberfläche, parallele produktive Transkription mit beiden Modellen und automatischer Fallback.
- Entfernen von faster-whisper, Änderungen an der Audioaufnahme, VAD, LLM- oder TTS-Verträgen sowie ein neuer Streaming-Modus.
- Eine allgemeingültige Benchmark-Aussage aus einer einzelnen Aufnahme oder eine garantierte Verbesserung gegenüber faster-whisper.
