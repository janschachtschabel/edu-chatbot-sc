"""06-ablaeufe/<id> — ein Ablauf je Dokument (Paket A1, Plan 2026-11-05 §4, §9; seit AS-0 ein
Ordner wie die Muster, Plan 2026-11-09 — vorher eine Liste im Bereich ``06-ablaeufe/katalog``).

Ein Ablauf ist ein Zeiger durch feste Schrittarten; seine Daten liegen als Teile im Vorgang
(``services/vorgaenge``). Das Modell beschreibt nur die Form — was der lokale Treiber sicher
ausführen kann, prüft ``services/ablauf/pruefung`` beim Speichern (Ziele, Ende, Module, Werkzeuge,
Teilnamen, Schleifen).

Schrittarten (A1): ``nachricht`` (Text), ``modul`` (ein UI-Modul mit Daten, ``abfragen`` wartet auf
die Antwort), ``werkzeug`` (ein Dienst oder ein lesendes MCP-Werkzeug, Ergebnis → Teil; seit
Paket S auch ein schreibendes WLO-Werkzeug mit ``freigabe``),
``verzweigung`` (Regeln ``wenn_teil``/``wenn_gewaehlt`` → ``dann``, zuletzt ``sonst``), ``ende``;
seit A2b ``agent`` (die KI arbeitet mit der Person, nur mit den genannten Werkzeugen).
Seit AS-3a tragen ``nachricht`` und ``modul`` Schnellantworten (``optionen``, ``freitext``): der
Schritt wartet, die Wahl verzweigt direkt. Seit AS-4a beschreibt ``start`` die Startdaten, die ein
Ablauf mit dem Auslöser ``extern`` von der Gastseite annimmt (``services/ablauf/startdaten``).
"""

from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, ConfigDict, Field, model_validator

from boerdi.domain.config_models._shared import (
    AreaModel,
    Catalog,
    Choices,
    NurBei,
    SchrittZiel,
    Sprachen,
    TeilWerte,
    Textarea,
    WeiterRegeln,
)

_ID = r"^[a-z][a-z0-9_]{0,39}$"
#: Form einer Ablauf- oder Schritt-Kennung — auch für Endpunkte, die eine Ablauf-ID annehmen (K1b).
ID_FORM = _ID
#: Der Ordner der Abläufe (AS-0): ``06-ablaeufe/<id>``, die Kennung ist der Schlüssel.
ORDNER = "06-ablaeufe"
#: Vergeben: so hieß bis AS-0 der Bereich mit allen Abläufen (Migration 0021).
RESERVIERT = frozenset({"katalog"})
#: TW-3: höchstens so lang ist der Startknopf eines KI-Schritts (wie ein Chip-Label).
STARTKNOPF_ZEICHEN = 60


def _ohne_leere_saetze(wert: Any) -> Any:
    """Paket S (Review S1, Befund 4): leere Sätze je Sprache fallen weg; bleibt keiner, ist die
    Freigabe nicht gesetzt (das Studio speichert eine leere Zeile als ``{"de": ""}``)."""
    if wert == "":
        return None
    if isinstance(wert, dict):
        wert = {k: v for k, v in wert.items() if not (isinstance(v, str) and not v.strip())}
        return wert or None
    return wert


def _leer_ist_nicht_gesetzt(wert: Any) -> Any:
    """Das Studio speichert eine geleerte Liste als ``[]`` — sie zählt wie nicht gesetzt (sonst
    änderte sie die Fassung, ``treiber.fassung`` lässt nur ``None`` weg)."""
    return None if wert == [] else wert


class WennWert(AreaModel):
    """AS-3c (Plan 2026-11-09, D4): eine Stelle eines Teils mit einem Wert vergleichen
    (``services/ablauf/vergleich``)."""

    #: ``teil.<name>`` oder ``teil.<name>.<pfad>``.
    quelle: str = Field(max_length=200)
    vergleich: Annotated[str, Choices("gleich", "enthaelt", "vorhanden", "leer", "groesser",
                                      "kleiner")] = Field(
        pattern=r"^(gleich|enthaelt|vorhanden|leer|groesser|kleiner)$")
    #: Leer bei ``vorhanden`` und ``leer``; bei ``groesser``/``kleiner`` eine Zahl. Plan 2026-11-16
    #: (zweites Review TG-4–6, H; Nachprüfung, MINOR 5): oder eine Stelle ``{teil.<name>[.<pfad>]}``
    #: — verglichen wird mit deren Wert (fehlt sie, greift die Regel nicht); die Prüfung prüft sie
    #: wie die Quelle (``pruefung._stelle``), eine Zahl ist dann nicht nötig.
    wert: str | None = Field(default=None, max_length=200)


class Weiter(AreaModel):
    """Eine Regel der Verzweigung — die erste passende gilt; ``sonst`` zuletzt."""

    wenn_teil: str | None = None
    wenn_gewaehlt: str | None = None
    #: AS-3c: Vergleich einer Stelle eines Teils — allein, ohne ``wenn_teil``/``wenn_gewaehlt``.
    #: Vorgabe ``None`` (wegen ``treiber.fassung``).
    wenn_wert: WennWert | None = None
    #: AS-7a (F-6): Pfadmuster (``domain/seiten_muster``) auf die Seite des Zuges — allein wie
    #: ``wenn_wert``. Vorgabe ``None`` (wegen ``treiber.fassung``).
    wenn_seite: Annotated[list[Annotated[str, Field(max_length=200)]] | None,
                          BeforeValidator(_leer_ist_nicht_gesetzt)] = None
    dann: str | None = None
    sonst: str | None = None


class AgentSchritt(AreaModel):
    """Paket A2b: was die KI in einem ``agent``-Schritt darf — Grenzen prüft ``pruefung``."""

    #: Lesende WLO-Werkzeuge und UI-Module (mit Agent-Freigabe), 1 bis 10.
    werkzeuge: list[Annotated[str, Catalog("agent_werkzeuge", fest=True)]] = []
    #: Hinweis an die KI je Sprache (steht in der Zeile ``[ABLAUFSCHRITT — …]``).
    hinweis: Annotated[dict[str, Annotated[str, Textarea()]] | None, Sprachen()] = None
    #: Der Teil, den der Schritt hervorbringen soll; fehlt er bei „Weiter“: ``bei_fehler``, sonst
    #: wartet der Lauf weiter.
    ausgabe: Annotated[str, Catalog("vorgang_teile")] | None = None
    #: Züge am Schritt, bis die KI auf „Weiter“ verweist (1 bis 20).
    zuege: int = 5
    #: Plan 2026-11-11, TW-2: Vorgaben der Redaktion für die Module dieses Schritts, je Sprache
    #: (etwa „bei Lehrplänen Lernfelder als Ebene 1“). Sie gehen in den Systemteil eines Dienstes
    #: wie ``ui_strukturentwurf`` — Text der Redaktion, nie Eingabe der Person. Vorgabe ``None``
    #: (wegen ``treiber.fassung``).
    vorgaben: Annotated[dict[str, Annotated[str, Textarea(), Field(max_length=2000)]] | None,
                        BeforeValidator(_ohne_leere_saetze), Sprachen()] = None
    #: Plan 2026-11-11, TW-3: eine Schnellantwort beim Eintritt in den Schritt (je Sprache) — ihr
    #: Text geht als Nachricht der Person an die KI, die dann loslegt. Vorgabe ``None``.
    startknopf: Annotated[dict[str, Annotated[str, Field(max_length=STARTKNOPF_ZEICHEN)]] | None,
                          BeforeValidator(_ohne_leere_saetze), Sprachen()] = None
    #: Plan 2026-11-16, TG-5 (G-E8): die Antworten dieses Laufs belegen die Argumente von
    #: ``ui_strukturentwurf`` vor (``umfang`` → ``tiefe``/``anzahl_oben``, ``stufe`` →
    #: ``bildungsstufe``, ``thema``; ``zweck``, ``publikum``, ``soll_ist``, ``hinweise`` als
    #: Hinweise; ``services/ablauf/vorbelegung``). Ein Argument der KI geht vor. Abgewählt
    #: (``False``) ist nicht gesetzt — Vorgabe ``None`` (wegen ``treiber.fassung``).
    vorbelegen: Annotated[bool | None, BeforeValidator(lambda w: None if w is False else w)] = None
    #: Plan 2026-11-19, A2 (E4): feste Argumente je Werkzeug des Schritts (``{ui_strukturentwurf:
    #: {aus_dokument: true}}``) — der Server setzt sie in JEDEN Aufruf des Werkzeugs in diesem
    #: Schritt; anders als ``vorbelegen`` geht der Ablauf vor der KI (``ui_module/dienst.aufruf``).
    #: Sie gelten für neue Entwürfe — nicht mit ``vorlage: true`` (vertiefen, erneut zeigen; Review
    #: A, MAJOR 1). Nur UI-Module mit Dienst, nur Argumente ihres Schemas (``pruefung_feste``).
    #: Leer ist nicht gesetzt — Vorgabe ``None`` (wegen ``treiber.fassung``).
    feste_argumente: Annotated[dict[str, dict[str, Any]] | None,
                               BeforeValidator(lambda w: None if w == {} else w)] = None


class Umsehen(AreaModel):
    """WF-4 (Plan 2026-11-15): Auf diesen Seiten sieht sich die Person um, während ein ``seite``-
    Schritt wartet (die Angebote der Webseitenführung) — statt des Hinweises ``abweichung`` dieser
    Text, mit demselben Chip."""

    #: Leer ist ein Befund der Prüfung (``minItems`` kennt das Schema-Formular des Studios nicht).
    muster: list[Annotated[str, Field(max_length=200)]]
    text: Annotated[dict[str, Annotated[str, Textarea(), Field(max_length=600)]], Sprachen()]


class Schnellantwort(AreaModel):
    """AS-3a (Plan 2026-11-09, D2): eine Schnellantwort — ein Chip mit Label je Sprache; die Wahl
    führt zum Schritt ``ziel``."""

    id: str = Field(pattern=_ID)
    label: Annotated[dict[str, Annotated[str, Field(max_length=60)]], Sprachen()]
    ziel: Annotated[str, SchrittZiel()] = Field(pattern=_ID)
    #: WF-2 (Plan 2026-11-15): getippter Text trifft diese Option auch per Teilwort — ihre
    #: Beschriftungen und diese Wörter, ohne Groß/Klein (``treiber.wahl_aus_text``). Vorgabe
    #: ``None``, sonst änderte sich die Fassung jedes Ablaufs (``treiber.fassung``).
    synonyme: Annotated[Annotated[list[Annotated[str, Field(min_length=3, max_length=60)]],
                                  Field(max_length=30)] | None,
                        BeforeValidator(_leer_ist_nicht_gesetzt)] = None
    #: Plan 2026-11-16, zweites Review TG-2 (MAJOR 1): Teile, die diese Wahl aus dem Vorgang
    #: entfernt, bevor es weitergeht — etwa „Andere wählen“ das schon bereitgestellte ``document``.
    #: Vorgabe ``None`` wie ``synonyme`` (``treiber.fassung``).
    verwirft: Annotated[Annotated[list[Annotated[str, Field(pattern=_ID),
                                                 Catalog("vorgang_teile")]],
                                  Field(max_length=10)] | None,
                        BeforeValidator(_leer_ist_nicht_gesetzt)] = None


class TextAntwort(AreaModel):
    """Plan 2026-11-20, G2a: ein Chip, der wie getippter Text zählt — keine Wahl. Der Schritt
    nimmt ihn wie jeden Text: trifft er keine Option, kommt ``kein_treffer``, danach endet ein
    Ablauf mit ``endet_bei_text`` (in der Tour ist „Bin mir nicht sicher“ ein Fehlversuch)."""

    label: Annotated[dict[str, Annotated[str, Field(max_length=60)]], Sprachen()]


class Freitext(AreaModel):
    """AS-3a: getippter Text an einem Schritt mit Schnellantworten wird der Teil ``schreibt``,
    dann geht es zum Schritt ``ziel``."""

    ziel: Annotated[str, SchrittZiel()] = Field(pattern=_ID)
    schreibt: Annotated[str, Catalog("vorgang_teile")] = Field(max_length=40)


class Aufteilen(AreaModel):
    """Paket R1 (Plan 2026-11-12, R-E13, N14): eine lange Liste im Argument ``argument`` geht in
    Teilaufträgen zu je höchstens ``hoechstens`` Einträgen an die B-API — nacheinander, je
    „Stand prüfen“ der nächste. Mehr als ``auftrag_teile.MAX_TEILE`` Teile werden nie gestartet;
    die Teile werden dann größer (nichts fällt weg)."""

    argument: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
    hoechstens: int = Field(ge=1, le=200)


class Schritt(AreaModel):
    id: str = Field(pattern=_ID)
    typ: Annotated[str, Choices("nachricht", "modul", "werkzeug", "verzweigung", "agent",
                                "auftrag", "seite", "ende")] = Field(
        pattern=r"^(nachricht|modul|werkzeug|verzweigung|agent|auftrag|seite|ende)$")
    # K2c-1: ``NurBei`` sagt dem Studio, bei welchem ``typ`` ein Feld gilt (aus ``treiber`` und
    # ``pruefung`` gelesen; Wächter ``tests/test_ablauf_studio_k2c1.py``). Nur Schema — die Fassung
    # eines Ablaufs hängt an den Daten, nicht an der Auszeichnung.
    #: ``nachricht``/``ende``: der Text je Sprache; bei ``modul`` der Satz über dem Modul.
    text: Annotated[dict[str, Annotated[str, Textarea()]] | None, Sprachen(),
                    NurBei("typ", "nachricht", "modul", "agent", "auftrag", "seite", "ende")] = None
    #: Paket C (Plan 2026-11-20): eine feste Auswahl der UI-Module im Studio.
    modul: Annotated[Annotated[str, Catalog("ablauf_module", fest=True)] | None,
                     NurBei("typ", "modul")] = None
    #: Daten des Moduls (ein Werkzeug nimmt ``argumente``); ``{"$teil": "<name>"}`` liest aus dem
    #: Vorgang, mit ``"pfad": "a.b"`` eine Stelle darin (K2d-1), als Auswahl (``liste``/``wo``/
    #: ``feld``, AS-Da) eine Liste — nur innerhalb von ``daten``, nie als Ganzes.
    daten: Annotated[Annotated[dict[str, Any], TeilWerte()] | None, NurBei("typ", "modul")] = None
    #: Querschnitts-Review AS-D: eine Auswahl im Studio — seit Paket C (Plan 2026-11-20) fest:
    #: nur, was ein Schritt rufen darf; ein Bestandswert außerhalb bleibt sichtbar und markiert.
    werkzeug: Annotated[Annotated[str, Catalog("ablauf_werkzeuge", fest=True)] | None,
                        NurBei("typ", "werkzeug")] = None
    #: ``auftrag`` (Paket K1a): der Kestra-Flow hinter der b-api — nur, was der Betrieb
    #: freischaltet (K2c-1; seit Paket KF die Freigabe im Studio, ``01-base/kestra-flows``).
    flow: Annotated[Annotated[str, Catalog("ablauf_flows", fest=True)] | None,
                    NurBei("typ", "auftrag")] = None
    argumente: Annotated[Annotated[dict[str, Any], TeilWerte()] | None,
                         NurBei("typ", "werkzeug", "auftrag")] = None
    #: ``auftrag`` (Paket K2b): ``gesperrt`` — solange der Auftrag läuft, nimmt das Gespräch nur
    #: „Stand prüfen“, „Abbrechen“ und die Vorgangs-Knöpfe an; ``frei`` oder leer — es geht weiter.
    #: Vorgabe ``None``, nicht ``"frei"`` (Review K2b): ``treiber.fassung`` lässt nur ``None`` weg —
    #: eine andere Vorgabe änderte die Fassung jedes Ablaufs, und jeder wartende Lauf bräche ab.
    #: Zweites Review K2b, Befund 6: das Studio speichert „— nicht gesetzt —“ als ``""`` — das ist
    #: leer, kein 422 (der Validator außen, damit Muster und Auswahl im Schema bleiben).
    warten: Annotated[Annotated[str, Choices("frei", "gesperrt"),
                                Field(pattern=r"^(frei|gesperrt)$")] | None,
                      BeforeValidator(lambda w: None if w == "" else w),
                      NurBei("typ", "auftrag")] = None
    #: ``auftrag`` (Plan 2026-11-10, TB-F1, Nutzer-Entscheid N15): der Flow schreibt ins
    #: Repositorium (Metadaten, Sammlungen …). Der Chatbot sieht nicht in den Flow — die Redaktion
    #: legt es hier fest. Ein Auftrag braucht ohnehin die WLO-Anmeldung; der Vermerk steht im Studio
    #: und im Handbuch. Vorgabe ``None`` (wegen ``treiber.fassung``).
    repo_schreibt: Annotated[bool | None, NurBei("typ", "auftrag")] = None
    #: ``auftrag`` mit ``repo_schreibt`` (Plan 2026-11-20, P3, UO-3): wer dem Start zustimmt.
    #: ``freigabe`` (Vorgabe): die Freigabe-Box. ``upload``: der Klick „In edu-sharing
    #: ablegen und erschließen“ — nur für Knoten, die der Upload-Block dieses Laufs neu angelegt hat
    #: (``services/ablauf/upload_zustimmung``), sonst doch die Box. Vorgabe ``None`` (wegen
    #: ``treiber.fassung``); ``freigabe`` und ``""`` aus dem Studio sind nicht gesetzt.
    zustimmung: Annotated[Annotated[str, Choices("freigabe", "upload"),
                                    Field(pattern=r"^(freigabe|upload)$")] | None,
                          BeforeValidator(lambda w: None if w in ("", "freigabe") else w),
                          NurBei("typ", "auftrag")] = None
    #: ``ende`` (Plan 2026-11-11, Review TW-4, Befund 2; Nutzer N16): hier steigt die Person aus dem
    #: Ablauf aus. Einige Züge lang startet derselbe Ablauf nicht wieder von selbst (Wendung,
    #: Modul-Antwort, Werkzeug der KI, ``zug_basis.abgelehnt``); die Antwort bietet „Doch mit
    #: Ablauf“. Abgewählt (``False``) ist nicht gesetzt — sonst änderte es die Fassung.
    ausstieg: Annotated[bool | None, BeforeValidator(lambda w: None if w is False else w),
                        NurBei("typ", "ende")] = None
    #: Wohin das Ergebnis eines Werkzeugs geht (Teil des Vorgangs). An einer ``nachricht`` mit
    #: Schnellantworten (Plan 2026-11-10, TB-T1): das Label der gewählten Option als Text-Teil —
    #: so erreichen die Antworten auf die Kernfragen die Werkzeuge späterer Schritte.
    schreibt: Annotated[Annotated[str, Catalog("vorgang_teile")] | None,
                        NurBei("typ", "werkzeug", "auftrag", "nachricht")] = None
    #: ``werkzeug`` (Paket S): der Satz über der Vorschau eines schreibenden WLO-Werkzeugs, je
    #: Sprache. Ohne ihn ist ein schreibendes Werkzeug nicht erlaubt (``pruefung``); mit ihm legt
    #: der Schritt die Änderung vor und wartet auf die Freigabe der Person. Vorgabe ``None`` (wegen
    #: ``treiber.fassung``); leer (``""``/``{}`` aus dem Studio) ist nicht gesetzt.
    freigabe: Annotated[dict[str, str] | None, BeforeValidator(_ohne_leere_saetze), Sprachen(),
                        NurBei("typ", "werkzeug")] = None
    #: ``auftrag`` (Paket K2d-2): die Dateien des Ergebnisses (``outputId``), die beim Abholen
    #: geholt und als Text lesbar werden — im Teil unter ``texte.<outputId>``. Höchstens drei;
    #: Kennungen ohne Punkt (sie sind ein Glied eines ``$teil``-Pfads).
    dateien_holen: Annotated[list[Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]] | None,
                             Field(max_length=3), NurBei("typ", "auftrag")] = None
    #: ``auftrag`` (Paket R1): die Liste eines Arguments auf mehrere Aufträge verteilen. Vorgabe
    #: ``None`` (wegen ``treiber.fassung``); nicht zusammen mit ``dateien_holen`` (``pruefung``).
    aufteilen: Annotated[Aufteilen | None, NurBei("typ", "auftrag")] = None
    #: Nächster Schritt (Vorgabe: der folgende) bzw. die Regeln einer Verzweigung.
    weiter: Annotated[str | list[Weiter] | None,
                      NurBei("typ", "nachricht", "modul", "werkzeug", "verzweigung", "agent",
                             "auftrag", "seite"), WeiterRegeln()] = None
    bei_fehler: Annotated[str | None, NurBei("typ", "modul", "werkzeug", "agent", "auftrag"),
                          SchrittZiel()] = None
    #: AS-3a: Schnellantworten (höchstens 12, ``pruefung``; WF-2) — mit ihnen wartet der Schritt,
    #: und die Wahl verzweigt direkt. Vorgabe ``None`` (wegen ``treiber.fassung``).
    optionen: Annotated[Annotated[list[Schnellantwort], Field(max_length=50)] | None,
                        BeforeValidator(_leer_ist_nicht_gesetzt),
                        NurBei("typ", "nachricht", "modul")] = None
    #: AS-3a: getippter Text als Antwort (wird ein Teil) — auch ohne ``optionen``.
    freitext: Annotated[Freitext | None, NurBei("typ", "nachricht", "modul")] = None
    #: G2a (Plan 2026-11-20): Chips hinter den ``optionen``, die wie getippter Text zählen. Vorgabe
    #: ``None`` (wegen ``treiber.fassung``).
    text_antworten: Annotated[Annotated[list[TextAntwort], Field(max_length=3)] | None,
                              BeforeValidator(_leer_ist_nicht_gesetzt),
                              NurBei("typ", "nachricht")] = None
    #: Plan 2026-11-16, zweites Review TG-4–6 (A): an einer Frage mit Freitext treffen ``synonyme``
    #: nur, wenn der ganze getippte Text gleich ist — mit ``synonyme_im_satz`` auch als ganzes Wort
    #: mitten im Satz (nicht hinter einer Verneinung; trifft er mehrere Optionen, ist er Freitext).
    #: Für Fragen, die einen Satz einer Option zuordnen, etwa die Grundlage eines Themenbaums.
    #: Abgewählt ist nicht gesetzt — Vorgabe ``None`` (wegen ``treiber.fassung``).
    synonyme_im_satz: Annotated[bool | None, BeforeValidator(lambda w: None if w is False else w),
                                NurBei("typ", "nachricht")] = None
    #: Plan 2026-12-16 (MS-3, MS-E4): Mehrfachauswahl — die Schnellantworten sind Umschalter, ein
    #: eigener Knopf „Weiter“ schließt ab; ``schreibt`` bekommt eine Liste der deutschen Labels.
    #: Alle Optionen haben dasselbe Ziel (``pruefung``). Freitext bleibt eine Antwort (ein Text).
    #: Abgewählt ist nicht gesetzt — Vorgabe ``None`` (wegen ``treiber.fassung``).
    mehrfach: Annotated[bool | None, BeforeValidator(lambda w: None if w is False else w),
                        NurBei("typ", "nachricht")] = None
    #: WF-2 (Plan 2026-11-15): Hinweis je Sprache, wenn getippter Text keine Option trifft —
    #: einmal je Lauf und Schritt, mit denselben Chips; danach geht Text wie sonst an die KI. Nur
    #: an einem Schritt mit ``optionen`` und ohne ``freitext`` (``pruefung``).
    kein_treffer: Annotated[dict[str, Annotated[str, Textarea(), Field(max_length=600)]] | None,
                            BeforeValidator(_ohne_leere_saetze), Sprachen(),
                            NurBei("typ", "nachricht")] = None
    #: ``agent``: Werkzeuge, Hinweis, Ausgabe-Teil und Budget des freien Abschnitts.
    agent: Annotated[AgentSchritt | None, NurBei("typ", "agent")] = None
    #: AS-7a (F-1, F-2): ``seite`` — wohin der Chip führt (Pfad mit ``/`` oder ``https://``) und
    #: seine Aufschrift je Sprache; ``ankunft`` (Pfadmuster): der Lauf wartet, bis die Person dort
    #: ist. Vorgaben ``None`` (wegen ``treiber.fassung``).
    url: Annotated[Annotated[str, Field(max_length=500)] | None,
                   BeforeValidator(lambda w: w.strip() if isinstance(w, str) else w),
                   NurBei("typ", "seite")] = None
    label: Annotated[dict[str, Annotated[str, Field(max_length=60)]] | None, Sprachen(),
                     NurBei("typ", "seite")] = None
    ankunft: Annotated[list[Annotated[str, Field(max_length=200)]] | None,
                       BeforeValidator(_leer_ist_nicht_gesetzt), NurBei("typ", "seite")] = None
    #: WF-4 (Plan 2026-11-15): Hinweis je Sprache, wenn die Person auf einer anderen Seite landet,
    #: während der Schritt wartet — mit demselben Chip; der Lauf wartet weiter.
    abweichung: Annotated[dict[str, Annotated[str, Textarea(), Field(max_length=600)]] | None,
                          BeforeValidator(_ohne_leere_saetze), Sprachen(),
                          NurBei("typ", "seite")] = None
    #: WF-4: Seiten, auf denen sich die Person in Ruhe umsehen soll (eigener Text, derselbe Chip).
    umsehen: Annotated[Umsehen | None, NurBei("typ", "seite")] = None
    #: Review G2 (Plan 2026-11-20, MINOR 3): der Text je Sprache, wenn der wartende Schritt auf eine
    #: Wendung hin erneut erscheint (``seite_zug.wiederholen``) — die Tour zeigt dann den Schritt
    #: neu gerendert, nicht ihre Einstiegsbegrüßung. Leer: ``text``.
    text_erneut: Annotated[dict[str, Annotated[str, Textarea()]] | None,
                           BeforeValidator(_ohne_leere_saetze), Sprachen(),
                           NurBei("typ", "seite")] = None


class Ausloeser(AreaModel):
    #: AS-4a: ``extern`` — Start von der Gastseite (Widget-API ``startAblauf``, Attribut
    #: ``ablauf-start``) mit Startdaten; seit AS-5a bringt auch ``agent`` (Vorschlag der KI) Daten.
    art: Annotated[str, Choices("knopf", "agent", "text", "modul", "extern", "seite")] = Field(
        pattern=r"^(knopf|agent|text|modul|extern|seite)$")
    #: ``agent``: ``vorschlagen`` (die KI schlägt per Knopf vor, AS-5a) oder ``direkt`` (Plan
    #: 2026-11-10, TB-E3: der Ablauf startet nach der Antwort von selbst — derselbe Knopf, das
    #: Widget drückt ihn). ``direkt`` gilt nur für Abläufe, die nicht selbst schreiben; sonst
    #: bleibt es ein Vorschlag (``werkzeuge.ablauf_schreibt_selbst``; ein Upload-Feld zählt seit
    #: TW-6 nicht), und die Prüfung meldet es.
    #: Ohne ``pattern`` wie bisher: ein unbekannter Modus lädt und wird ein Prüfbefund.
    modus: Annotated[str, Choices("vorschlagen", "direkt")] = "vorschlagen"
    #: ``text``: Wendungen (keine regulären Ausdrücke) — kommt eine in der Nachricht vor, startet
    #: der Ablauf (``services/ablauf/ausloeser.per_text``).
    wendungen: list[str] = []
    #: ``modul``: dessen geprüfte Antwort startet den Ablauf nach dem Modul-Schritt, wenn sie den
    #: Teil ``wenn_teil`` bringt.
    modul: Annotated[str, Catalog("ablauf_module", fest=True)] | None = None
    wenn_teil: Annotated[str, Catalog("vorgang_teile")] | None = None
    #: AS-7a (F-7): ``seite`` — Pfadmuster; passt die Seite beim Öffnen, bietet das Widget den
    #: Ablauf unter der Begrüßung an (kein Start von selbst).
    muster: list[Annotated[str, Field(max_length=200)]] = []


class StartFeld(AreaModel):
    """AS-4a (Plan 2026-11-09 §5f, E2 A): ein Feld der Startdaten. Die Daten prüft
    ``services/ablauf/startdaten`` — sie sind Eingaben, nie Rechte."""

    #: Wie ein Teilname — ``{start.<name>}`` im Text, ``{"$teil": "start", "pfad": "<name>"}``.
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{1,29}$")
    typ: Annotated[str, Choices("text", "nodeid", "zahl", "ja_nein")] = Field(
        pattern=r"^(text|nodeid|zahl|ja_nein)$")
    pflicht: bool = False
    #: Wird in AS-5 die Beschreibung des Werkzeug-Parameters.
    beschreibung: Annotated[dict[str, Annotated[str, Field(max_length=200)]], Sprachen()] = {}
    #: Nur ``text``: längere Texte werden abgewiesen. Höchstens 500 — so prüft das Safety-Gate einer
    #: Direktaktion jedes Feld ganz (Querschnitts-Review AS-4, Befund 3). Im Text zeigt
    #: ``{start.name}`` höchstens 200 Zeichen (``platzhalter.MAX_ZEICHEN``).
    max_zeichen: Annotated[int, NurBei("typ", "text")] = Field(default=200, ge=1, le=500)


#: Titel, „wann“ und „nicht wann“ stehen bei jedem Agent-Zug in der Werkzeugbeschreibung —
#: begrenzt (Querschnitts-Review).
_Titel = Annotated[str, Field(max_length=120)]
_Wann = Annotated[str, Field(max_length=200)]


#: Eine Schritt- oder Teil-Kennung in einem Testfall (gedeckelt, Review AS-1).
_Kennung = Annotated[str, Field(max_length=40)]


class TestEingabe(AreaModel):
    """AS-1: was ein Testfall an einem wartenden Schritt eingibt — je nach Wartepunkt eines
    davon."""

    #: Der Schritt, an dem der Lauf dann wartet.
    bei: Annotated[str, SchrittZiel()] = Field(pattern=_ID)
    #: Die Antwort eines abfragenden Moduls (seine ``daten``, etwa ``{"gewaehlt": ["a"]}``).
    antwort: dict[str, Any] | None = None
    #: Das Ergebnis eines Auftrags oder einer eingelösten Freigabe.
    ergebnis: dict[str, Any] | None = None
    #: Der Auftrag ist gescheitert bzw. der Server lehnt die Freigabe ab.
    fehler: bool = False
    #: Sagt die Person ja oder nein zur Freigabe?
    freigabe: Literal["ja", "nein"] | None = None
    #: Was die KI an einem ``agent``-Schritt hinterlässt (Teilname → Wert) — an einem
    #: abfragenden Modul (Plan 2026-11-21): was der Server dabei schreibt (etwa ``ablage`` und
    #: ``strukturdokument`` beim Ablegen in WLO).
    teile: dict[str, Any] = Field(default_factory=dict)
    #: AS-3a: die gewählte Schnellantwort (ihre Kennung) …
    option: _Kennung | None = None
    #: MS-3 (Plan 2026-12-16): … oder mehrere Schnellantworten an einem Schritt mit ``mehrfach``.
    optionen: list[_Kennung] | None = Field(default=None, max_length=12)
    #: … oder der getippte Text an einem Schritt mit ``freitext``.
    text: str | None = Field(default=None, max_length=2000)
    #: AS-7a: die Seite, auf der die Person ankommt (an einem wartenden ``seite``-Schritt).
    seite: str | None = Field(default=None, max_length=500)


class TestErwartung(AreaModel):
    """AS-1: was nach den Eingaben gelten soll — nur, was gesetzt ist, wird verglichen."""

    #: Die besuchten Schritte in genau dieser Reihenfolge.
    weg: list[_Kennung] = Field(default_factory=list, max_length=200)
    #: ``nicht_gestartet``: eine Voraussetzung fehlt (ohne Anmeldung, Review AS-1, Befund 6).
    status: Literal["fertig", "fehler", "wartet_person", "wartet_ki", "wartet_auftrag",
                    "wartet_freigabe", "wartet_wahl", "wartet_seite",
                    "nicht_gestartet"] | None = None
    #: Der Schritt, an dem der Lauf zuletzt stand (Ende, Fehler oder Wartepunkt).
    ende: _Kennung | None = None
    #: Teile, die es am Ende gibt.
    teile: list[_Kennung] = Field(default_factory=list, max_length=20)


class AblaufTest(AreaModel):
    """AS-1 (Plan 2026-11-09 §5c): ein Testfall, mit dem echten Treiber simuliert — ohne LLM, MCP,
    Auftrag oder Freigabe (``services/ablauf/simulation``)."""

    name: str = Field(min_length=1, max_length=80)
    #: Teile vor dem Start (Teilname → Wert).
    teile: dict[str, Any] = Field(default_factory=dict)
    #: Ergebnis je ``werkzeug``-Schritt (Schritt-ID → Wert; ``null`` = liefert nichts). Reine
    #: Dienste ohne Netz rechnet die Simulation selbst, ein Eintrag hier überschreibt sie.
    werkzeuge: dict[str, Any] = Field(default_factory=dict)
    eingaben: list[TestEingabe] = Field(default_factory=list, max_length=30)
    erwartet: TestErwartung = Field(default_factory=TestErwartung)
    #: AS-4a: Startdaten wie von der Gastseite — sie gehen durch dieselbe Prüfung wie im Betrieb.
    start: dict[str, Any] | None = None
    #: AS-5a (Querschnitts-Review RB, Befund 2): woher die Startdaten kommen — ``gastseite``
    #: (Auslöser extern; Kennungen dürfen an lesende Werkzeuge) oder ``ki`` (Auslöser agent; ohne
    #: diese Rechte), wie im Betrieb.
    quelle: Annotated[str, Choices("gastseite", "ki")] = Field(
        default="gastseite", pattern=r"^(gastseite|ki)$")
    #: Review AS-1, Befund 6: angemeldet oder nicht — ohne Anmeldung startet ein Ablauf mit der
    #: Voraussetzung ``anmeldung`` nicht, Aufträge und Freigaben gehen zu ``bei_fehler``.
    angemeldet: bool = True
    #: Beginnen ab diesem Schritt — wie ein Modul-Auslöser nach dem beantworteten Modul; dazu die
    #: Wahl jenes Moduls (``gewaehlt``). Ohne ``ab``: ab dem ersten Schritt.
    ab: Annotated[str | None, SchrittZiel()] = Field(default=None, pattern=_ID)
    gewaehlt: list[_Kennung] = Field(default_factory=list, max_length=20)
    #: AS-7a (F-6): die Seite der Person beim Start (für ``wenn_seite`` und die Ankunft).
    seite: str = Field(default="/", max_length=500)


class AblaufArea(AreaModel):
    #: Paket K2c-4: das Studio setzt unter jeden Ablauf „Prüfen“
    #: (``POST /api/config/ablauf-pruefen``) und die Schrittfolge — nur eine Auszeichnung im Schema,
    #: die Daten bleiben.
    model_config = ConfigDict(extra="allow", json_schema_extra={"x-widget": "ablauf"})

    @model_validator(mode="before")
    @classmethod
    def _ohne_tour_chip(cls, daten: Any) -> Any:
        """Plan 2026-12-11 (Tour-Rückbau, E1): ``tour_chip`` gibt es nicht mehr — den Ablauf startet
        ein Startchip der Begrüßung (``domain/startchips``). Gespeicherte Fassungen tragen das Feld
        noch; es fällt beim Lesen still weg, statt als Zusatzfeld (``extra``) mitzureisen."""
        if isinstance(daten, dict) and "tour_chip" in daten:
            return {k: v for k, v in daten.items() if k != "tour_chip"}
        return daten

    id: str = Field(pattern=_ID)
    titel: Annotated[dict[str, _Titel], Sprachen()]
    #: AS-7c: Fließtext (bis 600 Zeichen) — eine Textfläche im Studio (Wächter ST-2f).
    beschreibung: Annotated[str, Textarea()] = Field(default="", max_length=600)
    wann: list[_Wann] = Field(default_factory=list, max_length=5)
    nicht_wann: list[_Wann] = Field(default_factory=list, max_length=5)
    #: Vorgabe aus: ein neuer Ablauf wirkt erst, wenn die Redaktion ihn einschaltet.
    aktiv: bool = False
    #: Zweites Review WF (Plan 2026-11-15): getippter Text, den ein wartender Schritt (Wahl oder
    #: Seite) nicht nimmt, beendet den Lauf still — die Nachricht geht an den Chat. Wie die
    #: eingebaute Web-Tour: eine Führung soll nicht unter jeder Antwort kleben bleiben. Am Ablauf,
    #: nicht an den Schritten: die Fassung wartender Läufe bleibt.
    endet_bei_text: bool | None = None
    ausloeser: list[Ausloeser] = []
    voraussetzungen: list[Annotated[str, Choices("anmeldung", "dokument_lesen")]] = []
    #: AS-4a: die Startdaten (höchstens 10 Felder) — Vorgabe ``None``; eine geleerte Liste zählt
    #: wie nicht gesetzt.
    start: Annotated[Annotated[list[StartFeld], Field(max_length=10)] | None,
                     BeforeValidator(_leer_ist_nicht_gesetzt)] = None
    #: 1–60 Schritte — geprüft in ``services/ablauf/pruefung`` (das Studio-Schema kennt kein
    #: ``minItems``/``maxItems``).
    schritte: list[Schritt] = []
    #: AS-1: Testfälle — „Tests ausführen“ im Studio (``POST /api/config/ablauf-testen``). Die
    #: Fassung eines Laufs hängt nur an den Schritten; Tests ändern sie nicht.
    tests: list[AblaufTest] = Field(default_factory=list, max_length=20)

