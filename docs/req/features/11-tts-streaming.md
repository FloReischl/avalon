# Streaming für Text-to-Speech

Status: Entwurf zur Freigabe

## Ziel und Umfang

Das Vorlesen von Chat-Nachrichten beginnt, sobald das erste abspielbare Audiostück vorliegt. Die Synthese weiterer Audiostücke läuft während der Wiedergabe weiter. Die Stücke werden vom Qwen-Container über Avalon-Backend und API bis zum Frontend fortlaufend und in ihrer ursprünglichen Reihenfolge weitergegeben; keine dieser Schichten wartet auf das Ende der vollständigen Synthese, bevor sie das erste Stück weitergibt.

Der bestehende API-Endpunkt und das bestehende nicht streamende `TextToSpeech.synthesize` bleiben für Aufrufer erhalten, die vollständiges WAV benötigen. Die bestehende MCP-Capability `content.create-audio` erzeugt weiterhin MP3-Dateien.

Diese Spezifikation ergänzt `10-faster-qwen3-tts.md` um Streaming. Wo sich Aussagen zur Synthese widersprechen, gelten für diesen Change die Aussagen dieser Spezifikation. Die ältere Spezifikation wird nicht verändert.

## Container-Service

- `deploy/faster_qwen3_tts` ersetzt seinen bisherigen Synthese-Endpunkt durch `synthesize_streaming`. Die Bereitschaftsprüfung und die Initialisierung des Modells und der Voice-Clone-Prompts bleiben bestehen.
- Die fixierte Bibliothek `faster-qwen3-tts==0.5.4` stellt `generate_voice_clone_streaming` bereit. Der Service verwendet den vorhandenen vorberechneten Voice-Clone-Prompt, die angeforderte Stimme und Deutsch. Modell und bestehende Versionsfixierungen bleiben unverändert.
- Die Bibliothek liefert Audio-Chunks mit Sample-Rate und Timing-Informationen. Jeder Audioblock wird als eigenständiges, vollständiges WAV bereitgestellt; Timing-Informationen müssen nicht an Avalon weitergegeben werden. Die WAV-Parameter eines Synthesevorgangs sind miteinander vereinbar.
- Der Container sendet jedes WAV-Stück unmittelbar nach seiner Erzeugung. Ein HTTP-Lesevorgang ist nicht notwendigerweise ein vollständiger Audioblock: Die Übertragung muss die Grenzen der WAV-Stücke ausdrücklich erkennbar machen.
- Bei Abbruch der Verbindung wird die laufende Generierung nach Möglichkeit beendet und werden keine weiteren Stücke angefordert. Die technische Umsetzung und die tatsächliche Abbruchlatenz sind zu verifizieren; eine garantierte sofortige Unterbrechung eines bereits laufenden Modellschritts wird nicht vorausgesetzt.

## Backend und vollständige Synthese

- Das Protokoll `TextToSpeech` erhält neben `synthesize` die Methode `synthesize_streaming`. Sie stellt die WAV-Stücke asynchron und in Reihenfolge bereit und erlaubt dem Aufrufer, den Verbrauch vorzeitig zu beenden.
- Der Qwen-Adapter nutzt den neuen Container-Endpunkt. Die bestehende Entfernung von Emojis, die Ablehnung leeren Texts, die Aufteilung langer Texte an natürlichen Grenzen und das Voice-Mapping gelten für beide Synthesewege. Textabschnitte werden in Reihenfolge verarbeitet; die Audio-Chunks jedes Abschnitts werden unmittelbar weitergegeben.
- `synthesize` verwendet denselben Streaming-Syntheseweg, sammelt dessen WAV-Stücke im Speicher und fügt deren Audioframes mit dem vorhandenen Python-Modul `wave` zu einem gültigen vollständigen WAV zusammen. Es wird dafür kein `ffmpeg`-Aufruf eingeführt.
- `content.create-audio` verwendet weiterhin `synthesize` und wandelt das vollständige WAV wie bisher mit `ffmpeg` und `libmp3lame` in MP3 um. Die Capability und ihr Aufrufvertrag bleiben bestehen.
- Der TTS-Anwendungsservice berücksichtigt die gesamte Lebensdauer eines Streaming-Vorgangs. Die bestehende Beschränkung auf eine gleichzeitig laufende Synthese, der Container-Lebenszyklus und die Wiedergabe-bezogene Freigabe beziehungsweise Idle-Entladung gelten auch für Streaming. Abbruch, Fehler und reguläres Ende dürfen keinen dauerhaft belegten Synthesestatus hinterlassen. Eine veraltete Wiedergabe-Abschlussmeldung darf einen neueren Vorgang nicht freigeben.

## Avalon API und Client

- Ein neuer Streaming-Endpunkt ergänzt den bestehenden TTS-Endpunkt. Er verwendet dieselbe Text- und Agentenauflösung, Stimme und Zugriffskontrolle wie der bestehende Endpunkt. Der bestehende Endpunkt liefert weiterhin ein vollständiges WAV und behält seinen bisherigen Vertrag.
- Die Streaming-Antwort überträgt vollständige WAV-Stücke fortlaufend in der richtigen Reihenfolge. Das Transportformat muss Stückgrenzen unabhängig von HTTP-Transportblöcken erhalten und das reguläre Ende eindeutig von einem Fehler während der Übertragung unterscheidbar machen. Ein Fehler nach Beginn der Antwort darf nicht als erfolgreicher Abschluss erscheinen.
- Ungültige Anfragen und belegte Synthese werden vor Beginn der Streaming-Antwort entsprechend dem bestehenden API-Verhalten gemeldet, soweit der Fehler zu diesem Zeitpunkt bekannt ist. Spätere Fehler werden über den Streaming-Vertrag erkennbar gemacht und mit technischem Kontext protokolliert.
- `AvalonClient` erhält eine entsprechende asynchrone Streaming-Methode, die die WAV-Stücke während des Empfangs bereitstellt. Ein vorzeitiges Beenden schließt den Stream und gibt zugehörige Ressourcen frei. Die vorhandenen Client-Methoden bleiben bestehen.
- Endpunktpfad, konkretes Framing, Fehlerdarstellung innerhalb des Streams und Client-Signatur werden in der technischen Ausarbeitung festgelegt und vor Implementierung zur Freigabe vorgelegt. Sie müssen die hier beschriebenen Eigenschaften erfüllen und möglichst einfach bleiben.

## Frontend

- **Vorlesen** verwendet den neuen Streaming-Endpunkt. Die Wiedergabe startet, sobald das erste abspielbare Stück empfangen und vorbereitet ist; weitere Stücke werden in Reihenfolge abgespielt, während die Synthese läuft.
- Wenn das nächste Stück noch nicht vorliegt, stockt die Wiedergabe und läuft nach dessen Eintreffen automatisch weiter. Während des Wartens auf das erste oder ein weiteres Stück zeigt der Mauszeiger nach Möglichkeit einen Spinner. Bei Fortsetzung, Abschluss, Abbruch oder Fehler wird der normale Mauszeiger wiederhergestellt.
- Unmittelbar nach Klick auf **Vorlesen** und bis zum Ende oder Abbruch des Vorlesevorgangs zeigt der Send-Button ein Stopp-Symbol. Ein Klick stoppt die Wiedergabe und bricht die laufende Synthese nach Möglichkeit ab. Währenddessen dient dieser Button nicht zum Senden einer Nachricht.
- Ein Klick auf **Vorlesen** bei einer beliebigen Nachricht, auch derselben, stoppt den laufenden Vorlesevorgang und startet anschließend die neu ausgewählte Nachricht. Der neue Vorgang beginnt erst, wenn der vorherige die Syntheseressource freigegeben hat. Späte Ereignisse des vorherigen Vorgangs dürfen den neuen Vorgang nicht verändern.
- Tritt vor dem ersten Audio ein Fehler auf, wird er unmittelbar angezeigt. Tritt nach Beginn der Wiedergabe ein Fehler auf, wird bereits empfangenes Audio zu Ende abgespielt und der Fehler anschließend angezeigt. Bei einem vom Nutzer ausgelösten Abbruch wird kein Synthesefehler angezeigt.
- Ein abgeschlossener oder gestoppter Vorgang gibt Wiedergabe-, Netzwerk- und Backend-Ressourcen frei. Auch nach Ende der Synthese bleibt der Vorlesevorgang bis zum Ende der gepufferten Wiedergabe aktiv.

## Fehler und Wiederholungen

Die bisherige nicht streamende Synthese sieht bei einem fehlgeschlagenen Abschnitt einen Container-Neustart und genau einen erneuten Versuch vor. Bei Streaming darf eine Wiederholung keine bereits ausgegebenen Audiostücke erneut abspielen oder unbemerkt fehlende Audioinhalte überspringen. Das konkrete Verhalten vor und nach Ausgabe des ersten Stücks eines Abschnitts ist bei der technischen Ausarbeitung festzulegen und zur Freigabe vorzulegen; eine automatische Wiederholung nach bereits ausgegebenem Audio ist nicht vorausgesetzt.

## Akzeptanz und Prüfung

- Ein Integrationstest weist nach, dass das erste abspielbare Stück über Container, Backend und API den Client erreicht, bevor die vollständige Synthese abgeschlossen ist. Mehrere unterschiedlich aufgeteilte HTTP-Leseblöcke ergeben dabei dieselben vollständigen WAV-Stücke in der richtigen Reihenfolge.
- `synthesize` liefert ein gültiges vollständiges WAV aus allen Stücken; die bestehende API und `content.create-audio` bleiben verwendbar. Die MP3-Konvertierung verwendet weiterhin `ffmpeg`.
- Tests prüfen Textvorverarbeitung, Voice-Mapping, Reihenfolge über mehrere Textabschnitte und die unveränderte Behandlung ungültiger Eingaben.
- Tests prüfen Belegung und Freigabe der Synthese bei Erfolg, Fehler und Abbruch sowie den Schutz gegen verspätete Ereignisse und Wiedergabe-Abschlussmeldungen.
- Frontend-Tests prüfen sofortigen Wiedergabestart, Warten und Fortsetzen, Stopp, erneutes Vorlesen derselben und einer anderen Nachricht, Anzeige des Stopp-Symbols und Wiederherstellung des Mauszeigers.
- Fehler vor dem ersten Stück werden sofort angezeigt; Fehler nach Beginn erst nach dem Abspielen der empfangenen Stücke. Reguläres Stream-Ende, Übertragungsfehler und Nutzerabbruch sind unterscheidbar.
- Ein manueller HITL-Test gegen den realen Container und das reale Frontend prüft hörbar den frühen Wiedergabebeginn, Reihenfolge, Unterbrechungen, Stopp und Neustart. Ein vorhandener MCP-HITL-Test prüft weiterhin die MP3-Erzeugung. HITL-Ausführung und Abnahme erfolgen durch Flo.

## Nicht im Umfang

- Streaming von Texteingaben während der Generierung oder eine Änderung des Chat-Generierungsvertrags.
- Neue Stimmen, Modellwechsel oder ein neues Audioformat für den bestehenden vollständigen TTS-Endpunkt.
- Neue MP3-Kodierung oder Änderungen am Vertrag von `content.create-audio`.
