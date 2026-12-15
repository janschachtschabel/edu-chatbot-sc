"""Themenbaum im Format v2 des Themenbaumgenerators (Plan 2026-12-15, RE-10/RE-10a).

v2 ist das Format an jeder Grenze: Events zur Redaktionsumgebung (``collectionTreeProposed`` /
``collectionTreeConfirmed``), der spätere Generator-Treiber und das Schreiben über
``createCollectionTree``. Seit TV-3 (Plan 2026-12-15, NV-1) sind auch die Blockdaten des
Strukturentwurfs ein Baum v2 (``wlo.themenbaum@2``; :mod:`.baum` liest, :mod:`.baum_bau`
schreibt); Chatbot-Angaben stehen unter ``metadata.generation.boerdi``. Gespeicherte Entwürfe
``wlo.sammlungsstruktur@1`` liest der eine Lese-Adapter :func:`.baum.lesen` (:mod:`.umwandlung`).

Herkunft: Format, Vokabular-Schnappschuss (``daten/``) und Teile des Verfahrens folgen dem
Themenbaumgenerator ``janschachtschabel/topic-tree-generator-11-2026`` (Stand ``854ec1d``,
Apache-2.0). Abweichungen sind an Ort und Stelle vermerkt.
"""
