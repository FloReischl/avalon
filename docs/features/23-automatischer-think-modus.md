# Automatischer Think-Modus

Status: Entwurf zur Freigabe

## Ziel und Umfang

Neben den expliziten Think-Einstellungen `true` und `false` wird `auto` angeboten, auch im Audio-Call und bei einzelnen STT-/Diktat-Eingaben im Chat. Für einen Turn mit `auto` entscheidet eine vorgeschaltete Analyse, ob der eigentliche Modellaufruf Thinking verwenden soll. Explizites `true` beziehungsweise `false` wird unverändert verwendet und löst keine Analyse aus.

Die Entscheidung ist eine Heuristik und kann falsch sein. Die zusätzliche Inferenz benötigt Ressourcen und kann durch das Laden des Analysemodells zusätzliche Zeit verursachen.

## Konfiguration

In `config.py` werden `think_mode_decision_model_key` mit dem initialen Wert `avalon_prompt_analysis` sowie die Zeichengrenzen mit initial 100 und 4000 Zeichen konfiguriert. Der Key wird analog zu `semantic_search_extraction_model_key` über die bestehende Modellkonfiguration aufgelöst; Host, Modellname und Kontextgröße stammen aus dem zugeordneten Modelleint­rag. Das Analysemodell ist unabhängig vom für die Antwort gewählten Chatmodell. Vorgesehen ist ein kleines Modell wie `qwen3:1.7b`.

`auto` kann außerdem als `think_mode` in der Modellkonfiguration gesetzt werden, beispielsweise in `deploy/blueprints/user.flo/models.yaml`.

## Entscheidung pro Turn

Für `auto` gelten die folgenden Regeln in dieser Reihenfolge:

1. Ist der aktuelle User-Prompt **länger als 4000 Zeichen**, wird direkt `think=true` verwendet. Es findet keine Analyse-Inferenz statt.
2. Ist der aktuelle User-Prompt **kürzer als 100 Zeichen** und ist ein vorheriger Turn aus User-Prompt und Agent-Response vorhanden, dessen beide Inhalte zusammen **kürzer als 4000 Zeichen** sind, werden der vorherige Turn und der aktuelle Prompt für die Analyse verkettet. Der vorherige Turn und die aktuelle Anfrage sind dabei eindeutig gekennzeichnet. Nach dem Verketten findet keine weitere Längenprüfung statt.
3. Andernfalls wird nur der aktuelle Prompt analysiert.

Ein aktueller Prompt mit exakt 100 oder 4000 Zeichen wird allein analysiert. Ein vorheriger Turn mit exakt 4000 Zeichen wird nicht hinzugefügt. Ist kein vorheriger vollständiger Turn vorhanden, wird nur der aktuelle Prompt analysiert.

Das Analyseergebnis wird als boolescher Think-Wert an den eigentlichen Modellaufruf übergeben und geloggt. Weder die Auswahl `auto` noch das Entscheidungsergebnis werden in der Datenbank persistiert. Jeder Input-Prompt mit `think=auto` durchläuft die Entscheidung erneut. Die Beurteilung gilt der aktuellen Anfrage; der optional hinzugefügte vorherige Turn dient als Kontext, etwa bei „Okay, bitte so umsetzen“ nach einem Plan. Im Audio-Call und bei einzelnen STT-/Diktat-Eingaben gelten diese Regeln pro Turn für die transkribierte User-Anfrage.

## Analyse-Prompt und Ausgabe

Der deutschsprachige Instruction Prompt verwendet einfache Few-Shot-Beispiele. Er erklärt, dass mehrstufiges Schlussfolgern, Fehlersuche, das Abwägen von Alternativen und das Auflösen widersprüchlicher Anforderungen für `true` sprechen; einfache Anfragen wie Übersetzungen, Zusammenfassungen, kreative Texte und Faktenfragen für `false`. Die konkrete Schwierigkeit ist maßgeblich, nicht allein die Kategorie. Die Beispiele enthalten beide Entscheidungen und verwenden dasselbe Ausgabeformat wie die eigentliche Antwort.

Das Analysemodell wird selbst mit `think=false` aufgerufen. Ollama erhält über `format` folgendes JSON-Schema:

```json
{
  "type": "object",
  "properties": {
    "think": { "type": "boolean" }
  },
  "required": ["think"],
  "additionalProperties": false
}
```

Die Antwort wird eingelesen und gegen das erwartete Format validiert. Eine gültige Antwort enthält genau das boolesche Feld `think`. Das Schema sichert das Format ab, nicht die inhaltliche Richtigkeit der Entscheidung.

Die Dauer jedes Analyse-Inferenzaufrufs wird auf INFO-Level protokolliert, auch im Audio-Call und bei fehlgeschlagenen Versuchen. So lässt sich der zeitliche Einfluss insbesondere auf Audio-Calls beurteilen.

## Fehlerbehandlung

Schlägt die Analyse-Inferenz fehl oder ist ihre Antwort ungültig, erfolgen zwei Wiederholungsversuche. Schlagen alle drei Versuche fehl, wird der technische Fehlerkontext protokolliert und der Fehler geworfen. Der eigentliche Modellaufruf findet dann nicht statt; es gibt keinen Fallback auf `think=true` oder `think=false`.

## Prüfung und Abnahme

- Explizites `true` und `false` unverändert weitergeben und prüfen, dass keine Analyse stattfindet.
- Modellauflösung über den neuen Key, `auto` in der Modellkonfiguration, `think=false` beim Analyseaufruf und das strukturierte Ausgabeformat prüfen.
- Konfigurierte Zeichengrenzen und INFO-Protokollierung der Dauer je Analyse-Inferenzaufruf prüfen, einschließlich Audio-Call und fehlgeschlagener Versuche.
- Für aktuelle Prompts mit 99, 100, 4000 und 4001 Zeichen sowie vorherige Turns mit 3999 und 4000 Zeichen die jeweiligen Regeln prüfen. Bei verkettetem Kontext keine weitere Längenprüfung vornehmen.
- Vorherigen Turn und aktuelle Anfrage eindeutig getrennt an die Analyse übergeben; fehlenden vorherigen vollständigen Turn berücksichtigen.
- Beide gültigen Entscheidungen an den eigentlichen Modellaufruf weitergeben. Bei Fehlern und ungültigen Antworten zwei Wiederholungsversuche, Fehlerprotokollierung und Fehlerweitergabe nach dem dritten Fehlversuch prüfen.
- Die Entscheidung loggen; weder `auto` noch das Entscheidungsergebnis in der Datenbank speichern. Aufeinanderfolgende Turns mit `auto` jeweils neu entscheiden.
- `auto` für Audio-Calls und einzelne STT-/Diktat-Eingaben anhand der transkribierten Anfrage prüfen.
- Die Qualität der Heuristik mit repräsentativen Anfragen und kurzen Folgeanfragen beurteilen. Die abschließende Abnahme erfolgt durch Flo.

