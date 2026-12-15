"""Themenbaum im Format v2 des Themenbaumgenerators (Plan 2026-12-15, RE-10/RE-10a).

v2 ist das Format an jeder Grenze: Events zur Redaktionsumgebung (``collectionTreeProposed`` /
``collectionTreeConfirmed``), der spätere Generator-Treiber und das Schreiben über
``createCollectionTree``. Im Chatbot lebt der Entwurf weiter als ``wlo.sammlungsstruktur``
(deutsche Feldnamen), ist aber verlustfrei auf v2 abbildbar (:mod:`.umwandlung`).

Herkunft: Format, Vokabular-Schnappschuss (``daten/``) und Teile des Verfahrens folgen dem
Themenbaumgenerator ``janschachtschabel/topic-tree-generator-11-2026`` (Stand ``854ec1d``,
Apache-2.0). Abweichungen sind an Ort und Stelle vermerkt.
"""
