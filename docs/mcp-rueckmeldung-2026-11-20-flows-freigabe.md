# Wunsch an den MCP: `WLO_BAPI_FLOWS=*` (2026-11-20)

Anlass: Im Chatbot gibt die Redaktion Kestra-Flows im Studio frei und kennzeichnet dort seit heute
auch, welche davon ins Repository schreiben. Ein neuer schreibender Flow braucht trotzdem weiter
einen Eintrag bei dir, bevor ein Ablauf ihn starten kann. Gelesen wurde dein Stand in
`wlo-mcp-server-sc` (`src/services/bapi/jobs.ts`).

## 1 Stand heute

- `WLO_BAPI_FLOWS` ist die Liste der Flows, die der MCP starten darf (`allowedFlows()`).
- Ohne die Variable gilt `DEFAULT_FLOWS`, also nur `edusharing.chatbot/node-metadata-write`.
  `none` schaltet alle ab.
- `listFlows()` schneidet die Antwort der b-api auf diese Liste zu.

Für die Person entscheidet ohnehin die b-api, was sie starten darf: Der MCP fragt
`GET /api/v1/jobs/flows` über den Proxy des Repositorys mit der Anmeldung der Person. Deine Liste
kann diese Menge nur verkleinern. Jeder neue Flow heißt deshalb: Variable ändern und den MCP neu
bereitstellen.

## 2 Wunsch

Eine Option `WLO_BAPI_FLOWS=*` mit der Bedeutung: alle Flows, die die b-api dieser Person
freigibt.

- Die Vorgabe bleibt, wie sie ist (nur `node-metadata-write`). `*` setzt der Betrieb bewusst.
- `none` und eine ausgeschriebene Liste verhalten sich wie heute.
- `wlo_list_flows` zeigte mit `*` die ungekürzte Antwort der b-api (nur aktive Flows).
  `wlo_start_flow` prüfte weiter Form, Vorschau und Bestätigung.

## 3 Abwägung

Dafür:

- Ein neuer Flow braucht nur noch die b-api (Labels, Rollen) und die Freigabe im Studio des
  Chatbots. Der MCP muss nicht neu bereitgestellt werden.
- Eine Stelle weniger, an der eine vergessene Zeile wie ein Fehler aussieht (`not_allowed`).

Dagegen:

- **Andere MCP-Clients.** Der Chatbot hat eine eigene Freigabe und eine eigene Kennzeichnung
  „schreibt ins Repository“. Ein anderer Client am selben MCP hat das nicht. Mit `*` sieht und
  startet er jeden Flow, den die b-api der Person freigibt. Die Grenze läge dann allein bei der
  b-api und bei deiner Bestätigung vor dem Start.
- Deine Liste ist heute eine zweite, unabhängige Sperre. Mit `*` entfällt sie für diese Anlage.

Deshalb bitten wir um eine Option und nicht um eine neue Vorgabe. Wenn dir `*` zu weit geht, wäre
auch ein Muster je Namensraum eine Hilfe (etwa `edusharing.chatbot/*`).

## 4 Was der Chatbot unabhängig davon tut

- Ein Ablauf startet nur Flows, die im Studio freigegeben sind (`B_API_JOBS_FLOWS` als Obergrenze).
- Ein als schreibend gekennzeichneter Flow startet nur an einem Schritt mit dem Vermerk „Flow
  schreibt ins Repository“, nach einer Rückfrage und der Freigabe-Box mit deiner Vorschau. Das
  wird beim Speichern geprüft und beim Start erzwungen.
  - Die Kennzeichnung ist eine Angabe der Redaktion. Der Chatbot sieht nicht in den Flow.
  - Ein schreibender Flow, der nicht gekennzeichnet ist, startete ohne Box.
- Die Zustimmung durch den Upload-Klick gilt weiter nur für `node-metadata-write`.

Am Chatbot ändert sich durch deine Entscheidung nichts. Es eilt nicht.
