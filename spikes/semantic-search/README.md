# CPU-Modelle für den Such-Spike

Nach dem lokalen Download der Basismodelle die CPU-Varianten erstellen:

```bash
ollama create qwen3:1.7b-cpu -f spikes/semantic-search/Modelfile.qwen3
ollama create gemma4:e2b-cpu -f spikes/semantic-search/Modelfile.gemma4
```

Die Varianten mit `ollama run qwen3:1.7b-cpu` beziehungsweise
`ollama run gemma4:e2b-cpu` starten. Während der Inferenz mit `ollama ps`
prüfen, ob für das jeweilige Modell `100% CPU` angezeigt wird. Explizite
Laufzeitparameter können die Einstellung aus dem Modelfile überschreiben.
