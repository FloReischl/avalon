# HITL: Frühzeitige Sprachausgabe im Dialog

Ausführung und Abnahme: Flo. Der Test verwendet das reale Frontend, Backend, Mikrofon, LLM und den Qwen-TTS-Dienst.

## Vorbereitung

- Dieselbe Maschine, dasselbe Mikrofon, dieselbe Lautstärke, denselben Agenten, dasselbe Modell und dieselbe TTS-Stimme für beide Messungen verwenden. Backend, LLM und TTS vor den Messungen starten und auf Betriebsbereitschaft warten.
- Zwei Versionen vergleichen: den Stand vor der Implementierung (`a9bf0b53`) und den zu prüfenden aktuellen Stand. Beide mit dem jeweils passenden Frontend und Backend betreiben. Vorhandene lokale Änderungen nicht überschreiben.
- In beiden Versionen dieselbe Frage stellen, zum Beispiel: „Erkläre mir in drei kurzen Sätzen, wie Regen entsteht.“ Pro Version drei Durchläufe mit einem neuen oder vergleichbaren Chat durchführen.

## Messung und Beobachtung

1. Dialog starten und die Begrüßung vollständig abwarten.
2. Die Frage in normaler Lautstärke stellen. Ab dem Ende der eigenen Sprache bis zum ersten hörbaren Wort des Agenten die Zeit messen. Die 700 ms Stilleerkennung sind Teil dieser Zeit.
3. Zeit und Antwort notieren. Beobachten, ob der Companion schon spricht, während im Chat weiterer Antworttext erscheint, und ob die Sprachausgabe vollständig, verständlich und in der richtigen Reihenfolge ist. Hörbare Pausen zwischen Abschnitten notieren.
4. Bei einer weiteren längeren Antwort während der Sprachausgabe den Stopp-Button drücken. Prüfen, dass die Ausgabe stoppt und nicht von selbst wieder beginnt, der Text weiterlaufen kann und der nächste Sprachzug nach Ende der Textgenerierung funktioniert.
5. Den Dialog beenden und erneut starten. Prüfen, dass keine alte Ausgabe nachträglich startet und der neue Dialog normal funktioniert.

Zeiten der drei Durchläufe je Version und besondere Beobachtungen gegenüberstellen. Die generierten Antworten und die Maschinenlast können variieren; ein Unterschied aus wenigen Durchläufen ist eine praktische Orientierung, kein kontrollierter Benchmark. Eine bestimmte Zeitersparnis ist nicht vorgegeben.
