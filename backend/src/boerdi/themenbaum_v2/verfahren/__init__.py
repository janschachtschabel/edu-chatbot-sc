"""Das Verfahren v2 des Themenbaumgenerators, nachgebaut im Chatbot (Plan 2026-12-15, TE-5).

Gleiches Anfrage- und Antwortformat wie ``POST /v2/topic-tree``; der Treiber
(:mod:`boerdi.themenbaum_v2.treiber`) wechselt per Schalter zum echten Generator.

Herkunft: ``janschachtschabel/topic-tree-generator-11-2026``, Stand ``854ec1d``, Apache License
2.0 (Text: ``LICENSE`` neben diesem Modul). Jede übernommene Datei nennt ihre Vorlage; geändert
wurden Namen, Kommentare, die LLM-Naht (``llm.py``), die Fehler (``fehler.py``) und die Grenzen
(``lauf.py``, ``abschluss.deckeln``).
"""

from boerdi.themenbaum_v2.verfahren.ablauf import FRIST_S, erzeuge
from boerdi.themenbaum_v2.verfahren.fehler import AnfrageFehler, LlmSchrittFehler, VerfahrenFehler
from boerdi.themenbaum_v2.verfahren.llm import LlmJson, llm_json_dienst

__all__ = ["FRIST_S", "AnfrageFehler", "LlmJson", "LlmSchrittFehler", "VerfahrenFehler",
           "erzeuge", "llm_json_dienst"]
