# Refactoring der Web- und News-MCP-Capabilities

Status: Entwurf; Implementierung und Abnahme offen

## Ziel und Umfang

Die bestehenden Capabilities für Websuche, Webabruf und Nachrichten erhalten aussagekräftige, voneinander unterscheidbare Namen und konsistente Parameter. Die Permission für Websuche und Webabruf wird zusammengeführt. Suchanbieter, Abrufverhalten und bestehende Ergebnisinhalte bleiben, abgesehen von der genannten Feldumbenennung, erhalten.

Diese Spezifikation beschreibt einen späteren Implementierungs-Change. `web.ai_search` ist für einen folgenden Change vorgesehen und nicht Teil dieser Spezifikation.

## MCP-Verträge

| Bisher | Neu | Änderung der Eingabe |
| --- | --- | --- |
| `web.search` | `web.serp_search` | `query` heißt `keywords` |
| `web.get_content` | `web.httpx_fetch` | `url` bleibt unverändert |
| `web.news_search` | `news.ai_search` | `topic` heißt `query` |
| `web.news_get_content` | `news.ai_fetch` | `topic` heißt `query`; `urls` bleibt unverändert |

- `web.serp_search(keywords, mode, timelimit, unseen)` verwendet weiterhin DuckDuckGo. Die Beschreibung nennt DuckDuckGo weiterhin; die Bedeutung und Standardwerte der übrigen Parameter und das Ergebnis mit `title`, `url` und `snippet` bleiben bestehen.
- `web.httpx_fetch(url)` behält das bestehende Abruf- und Extraktionsverhalten einschließlich HTTP/HTTPS, Redirect-Behandlung, Timeout, Inhaltsgrenze und Ergebnisfeldern `url`, `content` und `truncated`.
- `news.ai_search(query, days, max_results)` verwendet weiterhin Tavily. Die bestehende Description bleibt unverändert; Bedeutung und Standardwerte der übrigen Parameter bleiben bestehen.
- `news.ai_fetch(urls, query)` verwendet weiterhin Tavily zur Extraktion. Die Query behält die bisherige Bedeutung des Parameters `topic`; Verhalten und Ergebnisstruktur bleiben bestehen.
- In `NewsSearchResult` heißt `teaser` künftig `snippet`. Der Wert stammt weiterhin aus dem bisherigen Tavily-Ergebnisfeld `content`; alle anderen Felder bleiben unverändert. Das gilt auch für das veröffentlichte MCP-Schema und interne Verbraucher des Modells.
- Die alten Capability-Namen, Parameternamen und das Feld `teaser` gehören nicht mehr zum neuen Vertrag. Es werden keine zusätzlichen Kompatibilitäts-Aliase eingeführt.

## Berechtigungen

- `web.serp_search` und `web.httpx_fetch` sind beide der bestehenden Permission `web.search` zugeordnet. Die separate Permission `web.get_content` und ihre Zuordnung entfallen.
- Der Scope `duckduckgo.com` entfällt für `web.search` bis auf Weiteres. Die Permission darf weder die Suche an diesen Scope binden noch den Abruf auf diese Domain beschränken. Die bestehenden Regeln zur Gültigkeit und Bestätigung von Berechtigungen gelten weiterhin; Suchbegriffe und URLs müssen beim jeweiligen Aufruf korrekt verarbeitet und in einer erforderlichen Bestätigung erkennbar sein.
- In `deploy/blueprints/user/agents.yaml` entfallen alle drei vorhandenen `web.get_content`-Einträge sowie die `duckduckgo.com`-Scopes der vorhandenen `web.search`-Einträge. Die übrigen Einstellungen dieser Permission bleiben erhalten.
- `news.ai_search` und `news.ai_fetch` verwenden weiterhin die bestehende Permission `web.news`. Der Namespace-Wechsel der Capabilities benennt diese Permission nicht um und ändert ihre Berechtigungsregeln nicht.

## Aufrufer und Integration

- MCP-Registrierung, veröffentlichte Tool-Schemas, Autorisierungszuordnung und erforderliche Verarbeitung der jeweiligen Argumente verwenden die neuen Namen.
- Der Avalon-MCP-Client stellt die Web-Capabilities unter `client.mcp.web` und die News-Capabilities über einen eigenen NewsClient unter `client.mcp.news` bereit. Methoden und Argumente entsprechen den neuen Capability-Namen und Parametern; die bisherigen News-Methoden unter `client.mcp.web` entfallen.
- Workflow-SDK und betroffene Workflows werden an die neue Clientstruktur, den neuen MCP-Vertrag und das umbenannte Ergebnisfeld angepasst. Bestehende Funktionalität der Workflows bleibt erhalten.
- Agenten-Anweisungen und sonstige aktive Aufrufe verwenden die neuen Capability-Namen. Insbesondere werden die News-Anweisungen in den User-Blueprints angepasst.
- Die bestehende besondere Verarbeitung und Persistierung von Web-Suchergebnissen im Tool Runner funktioniert weiterhin für `web.serp_search`.
- Aktuelle MCP-Dokumentation und `docs/repomap.md` werden nach der Umsetzung an die tatsächliche Implementierung angepasst. Historische Spezifikationen müssen nicht umgeschrieben werden.

## Akzeptanz und Prüfung

- Die MCP-Toolliste und Schemas zeigen die vier neuen Namen und Parameter. Alte Namen sind nicht registriert; `NewsSearchResult` enthält `snippet` und nicht `teaser`.
- Tests prüfen die Weitergabe von `keywords` an die DuckDuckGo-Suche und von `query` an beide Tavily-Operationen sowie die unveränderten übrigen Parameter und Ergebnisse.
- Tests prüfen, dass beide Web-Capabilities über `web.search` autorisiert werden, der bisherige Domain-Scope nicht erforderlich ist und Such- beziehungsweise URL-Anfragen bei Bestätigung korrekt dargestellt und weitergegeben werden. Ohne entsprechende Berechtigung bleiben beide geschützt.
- Tests prüfen, dass beide News-Capabilities weiterhin über `web.news` autorisiert werden und dass die Entfernung von `web.get_content` sowie die angepassten Blueprint-Einträge konsistent sind.
- Bestehende Client-, Workflow- und Tool-Runner-Tests werden auf den neuen Vertrag aktualisiert. Sie prüfen insbesondere die Zuordnung der Web- und News-Methoden zu den jeweiligen Clients sowie die Weitergabe und Persistierung von Suchergebnissen.
- Relevante bestehende Tests für Webabruf und News-Verhalten bleiben erfolgreich. Ein realer HITL-Lauf ist für diesen Change nicht zusätzlich vorgeschrieben; seine Ausführung und die Abnahme liegen bei Flo.

## Nicht im Umfang

- Implementierung von `web.ai_search` oder Wechsel der bestehenden Such- und Extraktionsanbieter.
- Zusätzliche Capabilities, Änderungen am fachlichen Such- oder Extraktionsverhalten und ein allgemeiner Umbau des Permission-Modells.
