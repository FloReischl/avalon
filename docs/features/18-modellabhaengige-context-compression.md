# Modellabhängige Context Compression

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Die Context Compression berücksichtigt die konfigurierte Kontextgröße des zuletzt erfolgreich für eine Inferenz verwendeten Modells. Die vorhandene Kompressionsmechanik bleibt erhalten, soweit diese Spezifikation sie nicht ausdrücklich ändert.

## Modell und Konfiguration

- Für die Kompression wird das Modell der letzten erfolgreichen Inferenz des Chats verwendet. Der bei der Inferenz verwendete `model_key` wird nach erfolgreicher Inferenz gesetzt und bestimmt sowohl das Kompressionsmodell als auch dessen konfigurierte Kontextgröße (`num_ctx`). Damit wird ein zusätzlicher Modellwechsel für die Kompression vermieden.
- Die Schwellen werden in der `config.py` als konfigurierbare Prozentwerte hinterlegt: Trigger **75 %**, Ziel **25 %**, Akzeptanzgrenze **50 %**. Sie beziehen sich auf die konfigurierte Kontextgröße des verwendeten Modells und ersetzen die bisherigen festen Token-Schwellen.
- Die bestehende modellunabhängige Schätzung mit drei Zeichen pro Token bleibt erhalten.

## Auslösung und Budget

- Wie bisher wird nach abgeschlossenen Turns asynchron geprüft, ob eine Kompression nötig ist. Sie wird ausgelöst, wenn die geschätzte Größe des aktiven Kontexts **größer als 75 %** der konfigurierten Kontextgröße ist. Bei genau 75 % erfolgt keine Kompression.
- Die 25 % und 50 % beziehen sich jeweils auf den **gesamten aktiven Kontext** nach der Kompression. Dazu gehören der feste Kontext, der komprimierte historische Kontext und die erhaltenen neueren Nachrichten.
- Für jeden Kompressionsversuch wird das Zielbudget aus `num_ctx × 25 %` berechnet. Wie bisher werden davon der feste Kontext und die für diesen Versuch geschützten Nachrichten abgezogen. Das verbleibende Budget wird mit drei Zeichen pro Token in ein Zeichenbudget umgerechnet und dem Modell als konkrete maximale Ausgabegröße für das vollständige strukturierte Ergebnis übergeben. Das Modell erhält keine Prozentrechnung als Aufgabe.
- Die Berechnung erfolgt bei jedem Versuch erneut, sodass eine Änderung der geschützten Nachrichten berücksichtigt wird.

## Ergebnis und bestehende Mechanik

- Ein gültiges Ergebnis wird akzeptiert, wenn der gesamte aktive Kontext anschließend **höchstens 50 %** der konfigurierten Kontextgröße umfasst. Die 25 % sind das angestrebte Ziel für die Generierung und keine zusätzliche harte Akzeptanzgrenze.
- Liegt ein gültiges Ergebnis oberhalb von 50 %, greift die bestehende deterministische Entfernung der am wenigsten erhaltenswerten Summaries, bis die 50-%-Grenze eingehalten ist. Stars bleiben dabei wie bisher erhalten. Ein Ergebnis zwischen 25 % und einschließlich 50 % darf nicht allein wegen Überschreitung des 25-%-Ziels beschnitten werden.
- Kann die 50-%-Grenze auf diese Weise nicht erreicht werden, gilt die bestehende Mechanik: zunächst geschützte jüngere Gesprächsrunden werden bei einem weiteren Versuch einbezogen; die vorhandenen Regeln für Versuche, Validierung, Fehlerbehandlung und Persistenz bleiben erhalten.
- Die übrigen bestehenden Abläufe bleiben erhalten, einschließlich geschützter Gesprächsrunden, Verarbeitung und Struktur des komprimierten Kontexts, versionierter Speicherung und Behandlung veralteter Kompressionsjobs sowie der Wiederherstellung des Kontexts nach dem Löschen von Nachrichten. Die neuen modellabhängigen Budgets gelten auch dort, wo die bestehende Mechanik Kompression durchführt.

## Beispiele

Bei einer konfigurierten Kontextgröße von 32.768 Tokens liegt der Trigger bei mehr als 24.576 Tokens, das Ziel bei 8.192 Tokens und die Akzeptanzgrenze bei 16.384 Tokens. Vom Zielbudget werden vor der Umrechnung in Zeichen der feste Kontext und die geschützten Nachrichten abgezogen.

Bei 16.384 Tokens liegen Trigger, Ziel und Akzeptanzgrenze entsprechend bei mehr als 12.288, bei 4.096 und bei 8.192 Tokens.

## Akzeptanz und Prüfung

- Tests prüfen die modellabhängigen Schwellen für 16k- und 32k-Modelle einschließlich der Grenzen: keine Auslösung bei genau 75 %, Auslösung darüber und Akzeptanz bei genau 50 %.
- Tests prüfen, dass das Modell der letzten erfolgreichen Inferenz für Kompression und Kontextgröße maßgeblich ist und nicht ein zwischenzeitlich anders ausgewähltes Modell.
- Tests prüfen das konkrete Zeichenbudget nach Abzug des festen Kontexts und geschützter Nachrichten sowie seine Neuberechnung, wenn geschützte Nachrichten einbezogen werden.
- Tests prüfen, dass ein gültiges Ergebnis zwischen 25 % und 50 % unverändert akzeptiert wird und oberhalb von 50 % die bestehende deterministische Entfernung und gegebenenfalls die bestehende weitere Behandlung greift.
- Relevante bestehende Tests für Text- und Audio-Turns, Wiederherstellung, Fehlerbehandlung und versionierte Persistenz bleiben erfolgreich.
