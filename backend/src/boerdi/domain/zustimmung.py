"""Die Zustimmung des Menschen zu einer offenen Abnahme (S4, 2026-08-14).

Aus ``domain/write_confirm`` gelöst (Paket 9, Review Paket 7 — Dateigrößen): dort
steht der Wall um den Schlüssel, hier die Frage, ob eine Nachricht eine Abnahme
ist. Ob ein Zug eine Abnahme ist oder eine Nachbesserung, steht **nicht in den
Argumenten des Modells** — beide Male ruft es dasselbe Werkzeug mit ähnlichen
Werten. Es steht in der Nachricht des Menschen.
"""

from __future__ import annotations

import re
import unicodedata

# Stämme, die eine Abnahme tragen. Umlaute sind aufgelöst, weil ``_woerter``
# vor dem Vergleich normalisiert. Die beiden Knopf-Beschriftungen aus
# ``i18n/bot_text`` („Ja, so ausführen" / „Yes, go ahead") fallen bewusst unter
# diese Stämme — dann braucht dieses Modul keine Sprachkenntnis und keinen
# Parameter. Ein Test klemmt genau das fest: wer den Knopf umbenennt, ohne
# einen Stamm zu treffen, bekommt einen roten Test und keine stille Schleife.
# Seit S1 (Plan 2026-11-20) trägt der Zug des Chips genau diese Beschriftung als Nachricht
# (``services/write_approval.chip_kennung``); geht er als Text weiter (Angaben zu groß zum
# Merken), zählt sie hier als Zustimmung.
_ZUSTIMMUNG = frozenset({
    "ja", "jawohl", "bestatige", "bestatigen", "bestatigt", "bestatigung",
    "ausfuhren", "ausfuhrung", "abnehmen", "ok", "okay", "passt", "einverstanden",
    # Paket 7 (K1, Nutzer 2026-10-09): Gatekeeper-Skills fragen nach „Freigabe“.
    # Ganze Wörter wie alle hier — „frei“ allein zählt nicht.
    "freigabe", "freigeben", "freigegeben", "freigebe",
    "yes", "confirm", "confirmed", "ahead", "proceed",
})

# Was daneben stehen darf (Review Paket 9, MAJOR 2). Bis dahin zählte jeder kurze
# Satz mit einem Zustimmungs-Wort, solange keines aus einer Liste von Verneinungen,
# Vorbehalten und Ablehnungen darin stand — und die wurde nie vollständig:
# „Freigabe aufgehoben“, „ok, vergiss es“ und „yes but use another title“ führten
# den Schreibvorgang aus. Seither gehört JEDES Wort zur Zustimmung oder hierher.
# Alles andere kostet eine zweite Frage — auch die Nachbesserung „ja, aber ändere
# den Titel“, die die alte Nutzlast gerade NICHT ausführen darf.
#
# Hier steht nichts, das verneint, aufschiebt oder allein „nein danke“ heißen kann:
# kein „danke“, kein „alles (gut)“, kein „gleich“, kein „mal“.
_BEIWORT = frozenset({
    "bitte", "gern", "gerne", "so", "genau", "klar", "gut", "super", "prima", "perfekt",
    "ich", "es", "das", "die", "der", "den", "ist", "und", "dann", "jetzt", "sofort",
    "direkt", "hiermit", "los", "weiter",
    # Die Freigabe erteilen, das Vorhaben ausführen.
    "mach", "mache", "machen", "gebe", "erteile", "erteilt", "speichern", "hinzufugen",
    "erstellen", "eintragen", "durchfuhren", "hochladen",
    # „Zum <Verb> bitte bestätigen.“ — so endet jede Vorschau des MCP-Servers, und
    # Skills geben den Satz zum Abtippen vor. Ohne „ablehnen“: dort ist das Wort
    # Vorgang und Absage zugleich, die Zustimmung trägt dann der Knopf.
    "zum", "anlegen", "ubernehmen", "aufnehmen", "herausnehmen", "entfernen",
    "annehmen", "hinterlegen", "umstellen",
    "please", "sure", "go", "do", "it", "i", "and", "then", "now", "that", "this",
    "fine", "good", "great", "perfect", "save", "create", "add", "apply",
})

# Eine Rückfrage ist keine Abnahme (Review Paket 7, A-3): „Welche Freigabe?“ trägt
# einen Zustimmungs-Stamm und hätte den offenen Vorgang ausgeführt. Fragewörter
# stehen in keiner der beiden Listen; das Zeichen braucht eine eigene Prüfung, denn
# „ja?“ besteht sonst nur aus Zustimmung.
_FRAGEZEICHEN = ("?", "？")
#: U+037E, das griechische Fragezeichen: es sieht aus wie „;“, und jede Normalform macht „;“
#: daraus — „ok;“ wäre glatt, „ok?“ ein Veto. Deshalb am ROHEN Text geprüft (Folgerunde zum
#: Bestätigungs-Review, Befund 3).
_GRIECHISCHES_FRAGEZEICHEN = chr(0x37E)

# Eine Abnahme ist kurz. Der Deckel haelt lange Saetze heraus, in denen ein
# „ja" nur beilaeufig vorkommt.
_WORTGRENZE = 6

_WORTTRENNER = re.compile(r"[^0-9a-z]+")
_UMLAUTE = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "s"})
#: Buchstaben als Symbol — für ``str.isalpha`` sind es Symbole, sie verschwänden als Trenner:
#: „Enclosed Alphanumerics“ (U+2460–U+24FF: eingekreist „ⓝ“, geklammert „⒩“) und „Enclosed
#: Alphanumeric Supplement“ (U+1F100–U+1F1FF: im Quadrat „🅽🅾“, „🆖“, und die Regionalzeichen der
#: Flaggen „🇳🇴“).
_BUCHSTABEN_ALS_SYMBOL = frozenset({*range(0x2460, 0x2500), *range(0x1F100, 0x1F200)})
#: Absage als Zeichen (Abschluss-Review S1, Befund B-3) — wie ein Veto-Wort. Die Grundzeichen:
#: Varianten (Hautton, Geschlecht, Darstellungs-Wähler) enthalten sie. Nur Eindeutiges.
#: Vollständig muss die Liste nicht sein: jedes andere Zeichen macht den Satz „nicht glatt“
#: (:func:`_fremde_zeichen`), und dann urteilt das Modell.
_ABSAGE_ZEICHEN = ("👎", "❌", "✖", "❎", "🚫", "⛔", "🛑", "🙅")
#: Zeichen, die NEBEN einem Zustimmungs-Wort stehen dürfen (Bestätigungs-Review, Befund 3) —
#: bewusst wenige, alle eindeutig bejahend. Allein tragen sie keine Zustimmung.
_ZUSTIMMUNG_ZEICHEN = "👍✅✔☑🙂😊👌🆗🙏"
#: Gewöhnliche Satzzeichen eines kurzen Satzes. Das Fragezeichen fehlt: es ist ein Veto.
_SATZZEICHEN = ".,!;:-–—…'\"„“”‚‘’«»()"
#: Ein Satz nur aus Buchstaben und Ziffern, Leerraum, :data:`_SATZZEICHEN` und
#: :data:`_ZUSTIMMUNG_ZEICHEN` — diese mit Hautton (U+1F3FB–U+1F3FF) und Darstellungs-Wähler
#: (U+FE0F) direkt dahinter. Welche BUCHSTABEN gelten, prüft :func:`_fremde_buchstaben`.
_NUR_GLATTE_ZEICHEN = re.compile(
    r"(?:[^\W_]|\s|[" + re.escape(_SATZZEICHEN) + "]"
    r"|[" + _ZUSTIMMUNG_ZEICHEN + "][\U0001F3FB-\U0001F3FF]?\uFE0F?)*")
#: Ein Gesicht aus Satzzeichen: „:“ oder „;“ direkt an einer Klammer, auch mit Nase („:(“, „;-)“,
#: „):“). Jedes Zeichen für sich steht auf der Liste — zusammen sagen sie etwas, das die Liste
#: nicht kennt („ja :(“). Folgerunde zum Bestätigungs-Review, Befund 3.
_GESICHT = re.compile(r"[:;]-?[()]|[()]-?[:;]")


def _normal(text: str) -> str:
    """``text`` in Unicode-Normalform NFKC (Abschluss-Review S1, Befund B-3).

    Ohne sie las die Wortliste an der Schreibung vorbei: eingekreiste, tiefgestellte oder
    Buchstaben voller Breite („ja ⓝⓔⓘⓝ“, „ok ₙₒ“) sind für ``str.isalpha`` teils Symbole und
    verschwanden als Trenner — übrig blieb das „ja“; ein zerlegter Umlaut („u“ + Trema, wie ihn
    macOS und Kopien aus PDFs liefern) fiel dagegen aus der Liste. NFKC macht daraus die
    Buchstaben, die gemeint sind."""
    return unicodedata.normalize("NFKC", text or "")


def _woerter(text: str) -> list[str]:
    """``text`` als Wortliste: normalisiert (:func:`_normal`), kleingeschrieben, ohne Umlaute."""
    flach = _normal(text).lower().translate(_UMLAUTE)
    return [w for w in _WORTTRENNER.split(flach) if w]


def _fremde_buchstaben(text: str) -> bool:
    """Steht in ``text`` ein Buchstabe, den :func:`_woerter` als Trenner wegwirft?

    S1-Review (Plan 2026-11-20, Befund 2): die Wortliste kennt nur ``a``–``z`` (Umlaute
    aufgelöst). Kyrillisch, Griechisch, Chinesisch, Arabisch und Akzent-Buchstaben verschwanden
    deshalb ganz — „ok нет не надо“ („ok nein, nicht nötig“) und „不 ok“ („nicht ok“) blieben als
    „ok“ übrig und führten die offene Änderung aus. Solche Buchstaben gehören zu einem Wort, das
    in keiner der beiden Listen steht; der Satz ist dann keine GLATTE Zustimmung, und über ihn
    urteilt wie über jeden freien Text das Modell (``services/zustimmung_pruefen``). Emoji und
    Satzzeichen sind keine Buchstaben — über sie urteilt :func:`_fremde_zeichen`.

    Abschluss-Review (Befund B-3): geprüft wird AUCH die Normalform — ein zerlegtes „á“ (a +
    Akzent) ist dort EIN fremder Buchstabe statt „a“ und Trenner —, und Buchstaben als Symbol
    zählen mit (:data:`_BUCHSTABEN_ALS_SYMBOL`). Der rohe Text bleibt daneben geprüft: was die
    Normalform zu ASCII macht („ℹ“ → „i“, Buchstaben voller Breite), war bisher fremd und bleibt
    es — die Normalisierung nimmt nur weg, sie macht nichts neu zu einer glatten Zustimmung
    (außer dem zerlegten Umlaut, der derselbe Buchstabe ist)."""
    roh = (text or "").lower().translate(_UMLAUTE)
    normal = _normal(text).lower().translate(_UMLAUTE)
    # „🆗“ liegt im Block der Buchstaben als Symbol und steht auf der Erlaubnisliste der Zeichen.
    # ``isalnum`` statt ``isalpha`` (Folgerunde, Befund 4): auch Ziffern außerhalb von ASCII
    # („ja ٠“, „ja ❶“, „ja 〇“) wirft die Wortliste als Trenner weg.
    return any((z.isalnum() and not z.isascii())
               or (ord(z) in _BUCHSTABEN_ALS_SYMBOL and z not in _ZUSTIMMUNG_ZEICHEN)
               for z in roh + normal)


def _fremde_zeichen(text: str) -> bool:
    """Steht in ``text`` ein Zeichen, das nicht auf der Erlaubnisliste steht?

    Bestätigungs-Review (Plan 2026-11-20, Befund 3): die Liste der Absage-Zeichen ließ sich nicht
    abschließen — „ja ✕“, „ok ✗“, „ja ✋“, „ja 🤔“, „¬ja“ und ein „ja“ mit unsichtbaren
    Tag-Zeichen dahinter (U+E0000–U+E007F) blieben glatte Zustimmungen, weil :func:`_woerter`
    alles außer ``a``–``z`` als Trenner wegwirft. Deshalb umgekehrt: glatt ist ein Satz nur, wenn
    JEDES Zeichen ein Buchstabe, eine Ziffer, Leerraum, ein gewöhnliches Satzzeichen oder ein
    Zustimmungs-Zeichen ist (:data:`_NUR_GLATTE_ZEICHEN`). Alles andere — fremde Symbole und
    Emoji, unsichtbare und Format-Zeichen (Breite null, Schreibrichtung, Verbinder), ein
    Durchstreichen — macht ihn „nicht glatt“: kein Veto, über ihn urteilt das Modell.

    Geprüft in Normalform NFC (der zerlegte Umlaut ist derselbe Buchstabe; was NFKC erst zu
    ASCII machte, bleibt hier fremd) UND in NFKC — wie in :func:`_fremde_buchstaben` nimmt die
    Normalisierung nur weg. Ein Gesicht aus erlaubten Satzzeichen zählt wie ein fremdes Zeichen
    (:data:`_GESICHT`)."""
    return any(_NUR_GLATTE_ZEICHEN.fullmatch(form) is None or _GESICHT.search(form) is not None
               for form in (unicodedata.normalize("NFC", text or ""), _normal(text)))


def _zeichen_veto(text: str) -> bool:
    """Ein Fragezeichen oder eine Absage als Zeichen (:data:`_ABSAGE_ZEICHEN`) — in der
    Normalform, damit auch „⁇“ und „⁉“ Fragezeichen sind; das griechische Fragezeichen am rohen
    Text (:data:`_GRIECHISCHES_FRAGEZEICHEN`)."""
    normal = _normal(text)
    return (_GRIECHISCHES_FRAGEZEICHEN in (text or "")
            or any(z in normal for z in (*_FRAGEZEICHEN, *_ABSAGE_ZEICHEN)))


# Das Veto (Paket 10, A-6): was eine Absage, einen Aufschub oder eine Änderung
# trägt, führt nie aus — auch wenn die LLM-Prüfung danach „zustimmung“ sagte.
# Nur Eindeutiges: ein Veto zu viel schneidet der Person den Weg über die LLM-Prüfung
# ab (dann bleibt ihr der Knopf). Ganze Wörter …
_VETO_WORT = frozenset({
    "nein", "nee", "ne", "no", "nicht", "nichts", "nie", "niemals", "nix", "stopp", "stop",
    "warte", "warten", "spater", "spaeter", "vergiss",
    "not", "nope", "nah", "never", "dont", "don", "wait", "later", "abort", "hold",
    "nevermind", "instead", "change",
})
# … und Wortanfänge (nach ``_woerter``: klein, ohne Umlaute).
_VETO_STAMM = (
    "kein", "abbrech", "abbruch", "abgebroch", "verweiger", "ablehn", "abgelehn", "widerruf",
    "storn", "absag", "abgesag", "aufheb", "aufgehob", "zuruckzieh", "zuruckgezog",
    "zuruckweis", "zuruckgewies", "vergess", "ander", "statt", "cancel",
)


def hat_veto(text: str) -> bool:
    """Trägt ``text`` eine Absage, Rückfrage oder Änderung? Dann gilt er nie als Zustimmung."""
    if _zeichen_veto(text):
        return True
    return any(w in _VETO_WORT or w.startswith(_VETO_STAMM) for w in _woerter(text))


def is_affirmation(text: str) -> bool:
    """Ist ``text`` eine glatte Zustimmung zu einer offenen Abnahme?

    Bewusst eng: jedes Wort gehoert zur Zustimmung oder ist ein harmloses
    Beiwort, der Satz ist kurz, und kein Buchstabe steht ausserhalb dieser
    Woerter (:func:`_fremde_buchstaben`) — und kein Zeichen ausserhalb der
    Erlaubnisliste (:func:`_fremde_zeichen`). Der Preis einer zu engen Regel ist eine
    ueberfluessige zweite Frage, der Preis einer zu weiten eine Aenderung, der
    niemand zugestimmt hat.
    """
    woerter = _woerter(text)
    if not woerter or len(woerter) > _WORTGRENZE:
        return False
    if _zeichen_veto(text):
        return False
    if _fremde_buchstaben(text) or _fremde_zeichen(text):
        return False
    if any(w not in _ZUSTIMMUNG and w not in _BEIWORT for w in woerter):
        return False
    return any(w in _ZUSTIMMUNG for w in woerter)
