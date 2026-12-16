# Agenten: Companion-Bilder und Audio

Status: Entwurf zur Freigabe

## Ziel und Umfang

Agenten besitzen ihre Companion-Konfiguration. Der angezeigte Companion folgt dem aktiven Chat; eine unabhängige Avatar-Auswahl entfällt. Bestehendes Verhalten bleibt unverändert, soweit es nicht ausdrücklich nachfolgend geändert wird.

## Konfiguration

- `~/.avalon/agents.yaml` ist die einzige Konfigurationsquelle für Agenten und ihre Companion-Assets. `avatars.yaml` und deren Deployment-Vorlage entfallen; bestehende Installationen stellt Flo selbst um. Es gibt keine Kompatibilität zum alten Agentenformat und keine automatische Migration.
- Das neue Format entspricht der bereitgestellten Vorlage: Jeder Agent besitzt `audio.voice`, `audio.greeting`, `images.default`, `images.portrait` und `images.animations`. Das bisherige Agentenfeld `portrait` entfällt. Bild-, Sprite- und Audio-Pfade werden direkt angegeben und wie bisher Laufzeitpfade aufgelöst; ein Avatar-`base_path` entfällt.
- Audio, Bilder und Animationen sind verpflichtend. Die bisherigen strukturellen Animationsregeln gelten pro Agent weiter, insbesondere eindeutige Schlüssel und die Pflichtanimationen `listening`, `speaking` und `thinking`. Zusätzliche Animationen, auch `custom`, bleiben unterstützt. Das bisherige reservierte Standardbild darf nicht durch einen Animationsschlüssel überschrieben werden.
- Die Konfiguration wird wie bisher beim Start geladen. `audio.voice` ist Bestandteil des Formats, ändert die aktuelle Stimmenauswahl aber noch nicht.
- Tests prüfen keine konkreten Werte oder Inhalte der persönlichen Konfiguration. Synthetische Testdaten dürfen Verhalten und Verträge prüfen.

## Verhalten

- Beim Öffnen oder Wechseln eines aktiven Chats erscheint das Standardbild des dem Chat zugeordneten Agenten. Ist kein Chat aktiv, insbesondere nach dem Schließen des Chatfensters, erscheint der Agent mit Schlüssel `default`. Ist der Chat-Agent nicht mehr konfiguriert, wird ebenfalls `default` angezeigt.
- Beim Wechsel des angezeigten Agenten wird eine laufende Animation unterbrochen. Der neue Companion erscheint mit seinem Standardbild; eine vorherige Animation wird nicht auf ihm fortgesetzt.
- Bei Wechsel oder Schließen des Chats während eines Calls bleibt der Call bestehen. Auch dann wird die Animation unterbrochen und der neue Companion wie oben angezeigt; die laufende Animation wird nicht auf ihn übertragen.
- Eine Begrüßung wird ausschließlich beim bisherigen Start des Audio-Modus abgespielt. Ein neuer Call verwendet die Begrüßung des dann angezeigten Agenten. Chatwechsel oder Schließen des Chatfensters lösen keine Begrüßung aus. Übriges Call-Verhalten und Stimmenauswahl bleiben unverändert.
- Portraits werden aus `images.portrait` des jeweiligen Agenten bezogen. Die bestehende Zuordnung von Nachrichten zu Agenten bleibt erhalten.
- Der Befehl `/avatar set` und die zugehörige unabhängige Avatar-Auswahl entfallen.

## Technischer Rahmen

Die bisher getrennten Agenten- und Avatar-Konfigurationen werden zu einem Agentenmodell zusammengeführt. Die bestehende Kommunikation zwischen Chatfenster, Companion und Backend wird so angepasst, dass der wirksame Agent und dessen Assets beim Chatwechsel konsistent aktualisiert werden. Asset-Zuordnung und Browser-Caching müssen verhindern, dass beim schnellen Wechsel ein Bild oder eine Begrüßung eines anderen Agenten angezeigt beziehungsweise verwendet wird. API- und interne Verträge dürfen insoweit angepasst werden, wie dies für diese Umstellung erforderlich ist; andere öffentliche Verträge und Autorisierung bleiben unverändert. Keine neuen Abhängigkeiten oder persistenten Datenmodelle.

## Akzeptanz und Prüfung

- Mit synthetischen Agenten werden die Auswahl beim Start, Chatwechsel, Schließen und unbekannten Chat-Agenten sowie die korrekte Zuordnung von Standardbild, Portrait, Animationen und Begrüßung überprüft.
- Ein Test deckt den Chatwechsel während eines Calls ab: Call bleibt bestehen, Animation endet, neuer Companion erscheint; ein neuer Call nutzt dessen Begrüßung.
- Bestehende relevante Tests für Agenten, Assets, Chat, Companion und Audio werden an den neuen Vertrag angepasst und ausgeführt. Tests für die entfernte Avatar-Auswahl entfallen mit dem Verhalten.
- Die manuelle Prüfung der Darstellung und eines echten Calls sowie die abschließende Abnahme erfolgen durch Flo. Keine HITL-Ausführung durch Codex.
