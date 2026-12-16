# Deferred Tool Loading für MCP-Tools

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Das Modell erhält MCP-Tool-Definitionen bedarfsgerecht, um den durch Tool-Schemas belegten Kontext zu reduzieren. Dies gilt für alle MCP-Tools, die dem jeweiligen Agenten zur Verfügung stehen.

## Verhalten

- Zu Beginn eines Chat-Turns erhält das Modell eine Übersicht der verfügbaren MCP-Tools mit ihren vorhandenen Namen und Beschreibungen, aber ohne deren vollständige Eingabeschemas. Die Übersicht bleibt während des gesamten Turns verfügbar.
- Ein dafür bereitgestelltes Tool ermöglicht dem Modell, anhand der Namen die vollständigen Definitionen eines oder mehrerer MCP-Tools in einer Anfrage anzufordern.
- Angeforderte gültige Definitionen werden dem Modell für die weitere Tool-Nutzung zur Verfügung gestellt und bleiben bis zum Ende des aktuellen Turns verfügbar. In einem späteren Turn müssen sie erneut angefordert werden.
- Für unbekannte oder für den Agenten nicht verfügbare Namen erhält das Modell jeweils eine Fehlermeldung. Bei einer Anfrage mit mehreren Namen werden gültige Definitionen dennoch geladen. Das Modell kann innerhalb des Limits weiterarbeiten.
- Die bestehende Grenze der Modellaufrufe innerhalb eines Turns steigt von fünf auf zehn. Modellaufrufe zum Anfordern von Definitionen zählen zu diesem Limit.
- Die bestehenden Regeln zur agentenbezogenen Verfügbarkeit und Autorisierung von MCP-Tools bleiben erhalten.

## Akzeptanz und Prüfung

- Automatisierte Tests prüfen, dass zunächst nur Namen und Beschreibungen der verfügbaren MCP-Tools sowie das Tool zum Anfordern von Definitionen bereitstehen.
- Tests prüfen das Nachladen einzelner und mehrerer Definitionen und deren Verfügbarkeit bis zum Ende des Turns sowie das erneute Anfordern in einem späteren Turn.
- Tests prüfen unbekannte und nicht verfügbare Namen sowie gemischte Anfragen: gültige Definitionen werden geladen, ungültige Namen einzeln gemeldet und die Verarbeitung kann fortgesetzt werden.
- Tests prüfen das Limit von zehn Modellaufrufen einschließlich der Aufrufe zum Nachladen von Definitionen.
- Relevante bestehende Tests für Tool-Aufrufe und Berechtigungen bleiben erfolgreich. Tests mit einem realen lokalen Modell zur Kontexteinsparung oder zum Ablauf sind nicht Bestandteil dieses Changes.

## Nicht im Umfang

- Turn-übergreifendes Caching geladener Tool-Definitionen oder von Tool-Aufrufen; dieses Thema wird separat behandelt.
- Änderungen an MCP-Tool-Verträgen oder am Berechtigungsmodell.
