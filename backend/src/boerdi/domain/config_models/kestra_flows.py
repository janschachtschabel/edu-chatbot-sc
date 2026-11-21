"""01-base/kestra-flows — welche Kestra-Flows ein Ablauf starten darf (Paket KF, Plan 2026-11-12).

Gelesen von ``config_loader.kestra_flows``; wirksam über ``services/auftraege/client`` (Regel K-E2:
im Studio freigegeben → diese, ``B_API_JOBS_FLOWS`` als Obergrenze; im Studio nichts → die
Umgebung wie bisher). Die Form ist dieselbe, die der Client beim Start prüft.
"""

from __future__ import annotations

import re
from typing import Annotated, Final

from pydantic import AfterValidator, Field, field_validator

from boerdi.domain.config_models._shared import AreaModel, Catalog

#: ``namespace/flowId`` (auch ohne Namespace) wie im Pfad der b-api. Das Muster prüft pydantic
#: (Rust-Regex, ohne Lookahead) und das Studio; :func:`ist_flow` dazu: kein Abschnitt nur aus
#: Punkten — ``../etc`` machte aus ``/api/v1/jobs/flows/{flow}`` einen anderen Pfad (Paket KF).
FLOW_FORM: Final = r"^[A-Za-z0-9_.\-]{1,100}(/[A-Za-z0-9_.\-]{1,100})?$"
_FLOW: Final = re.compile(FLOW_FORM)
_NUR_PUNKTE: Final = re.compile(r"^\.+$")


def ist_flow(text: str | None) -> bool:
    """Gültige Flow-Kennung — dieselbe Prüfung im Studio (Modell) und beim Start (Client)."""
    return bool(_FLOW.fullmatch(text or "")) and not any(
        _NUR_PUNKTE.fullmatch(teil) for teil in (text or "").split("/"))


def _flow(text: str) -> str:
    if not ist_flow(text):
        raise ValueError("keine gültige Flow-Kennung (namespace/flowId)")
    return text


#: Der Kestra-Flow, der die Metadaten abgelegter Materialien erzeugt (Seed „Themenbaum erstellen“).
METADATEN_FLOW: Final = "edusharing.chatbot/node-metadata-write"
#: Paket K, Review A4/A7: Flows, von denen bekannt ist, dass sie ins Repository schreiben — ein
#: Auftragsschritt mit einem davon braucht ``repo_schreibt`` (sonst ginge er den Direktweg ohne
#: Rückfrage als Zustimmung; ``pruefung``). Jeder schreibende Flow muss zudem beim MCP in
#: ``WLO_BAPI_FLOWS`` stehen (ab Werk nur dieser).
SCHREIBENDE_FLOWS: Final = frozenset({METADATEN_FLOW})

MAX_FLOWS: Final = 50


#: Eine Flow-Kennung der Freigabe — dieselbe Form für die Liste und für ihre Kennzeichnung.
_Form = Annotated[str, Field(pattern=FLOW_FORM, max_length=201), AfterValidator(_flow)]
#: Vorschläge der Freigabe: was die b-api meldet (``kestra_flows``).
_FlowKennung = Annotated[_Form, Catalog("kestra_flows")]
#: Review F/G (G4) — Vorschläge der Kennzeichnung: die wirksam freigegebenen Flows
#: (``ablauf_flows``, der Katalog des Auftragsschritts), denn nur die lassen sich kennzeichnen.
#: Offen, nicht fest: ein Flow, der im selben Speichern erst freigegeben wird, lässt sich tippen.
_Schreibender = Annotated[_Form, Catalog("ablauf_flows")]


class KestraFlowsSettings(AreaModel):
    """Die freigegebenen Flows — leer: es gelten die der Server-Umgebung (``B_API_JOBS_FLOWS``)."""

    #: Review 12.11., Befund 7: aus = keine Aufträge, auch nicht die der Umgebung — sonst ließ sich
    #: „keiner“ nicht ausdrücken, solange ``B_API_JOBS_FLOWS`` gesetzt ist (eine leere Liste fällt
    #: auf die Umgebung zurück).
    an: bool = True

    flows: list[_FlowKennung] = Field(default_factory=list, max_length=MAX_FLOWS)

    #: Paket G (Plan 2026-11-20, FS-6): die freigegebenen Flows, die ins Repository schreiben —
    #: zusätzlich zu :data:`SCHREIBENDE_FLOWS` (die Code-Liste bleibt Mindestmenge;
    #: ``client.schreibende_flows``). Eine zweite Liste statt Einträgen ``{flow, repo_schreibt}``:
    #: ``flows`` behält seine Form (Bestand, Seeds, Wächter, Kataloge lesen Zeichenketten), und
    #: ein Bestand ohne das Feld bleibt gültig.
    #: Review F/G (G2): das Modell prüft nur die Form. Dass ein gekennzeichneter Flow freigegeben
    #: ist — in ``flows``, bei leerer Liste in der Freigabe der Umgebung (``B_API_JOBS_FLOWS``,
    #: sonst die Werksvorgabe) —, prüft das Speichern (``config_guards``): die Umgebung kennt das
    #: Modell nicht, und eine Anlage ohne Studio-Liste könnte sonst keinen Flow kennzeichnen.
    schreibende_flows: list[_Schreibender] = Field(default_factory=list, max_length=MAX_FLOWS)

    @field_validator("flows", "schreibende_flows", mode="before")
    @classmethod
    def _ohne_doppelte(cls, wert: object) -> object:
        """Leerraum am Rand und Doppelte fallen weg — die Reihenfolge der Redaktion bleibt."""
        if not isinstance(wert, list):
            return wert
        gesehen: dict[str, None] = {}
        for eintrag in wert:
            text = eintrag.strip() if isinstance(eintrag, str) else eintrag
            if text != "":
                gesehen.setdefault(text, None)
        return list(gesehen)


class KestraFlowsArea(AreaModel):
    kestra: KestraFlowsSettings = KestraFlowsSettings()
