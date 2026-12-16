"""HTTP-layer rate limiting (P1-4, improvement V7 — default ON).

slowapi limiter keyed by the ALT ``_peer_ip`` semantics (chat.py:120-133):
``X-Forwarded-For`` is honoured ONLY when TRUST_FORWARDED_FOR is set (own
reverse proxy) — otherwise the client-spoofable header is ignored.

Storage comes from RATE_LIMIT_STORAGE_URI: ``memory://`` per process,
``valkey://`` for the cluster (P10-6). **Valkey, not Redis**: Redis 8 is
RSALv2/SSPLv1/AGPLv3 — all three on the §0 rule-1 deny list — while Valkey is
BSD-3-Clause and speaks the same protocol. The scheme also picks the CLIENT:
``limits`` uses valkey-py for ``valkey://`` and redis-py for ``redis://``, and
only the former is a dependency here, so a leftover ``redis://`` URI fails
loudly at startup instead of silently counting per process. Off-switch:
RATE_LIMIT_CHAT=off|0|none|false|disabled (evaluated per request via
``exempt_when``; the token itself never reaches slowapi's parser — see
``_chat_limit``).

**This is the OUTER limit.** It protects the process: one per-IP window,
deployment-tuned via env, answered with HTTP 429 before the graph starts. The
inner, editorially-tuned brake is ``services/rate_limits`` — per-session
windows from the safety config, answered with a friendly bubble in the chat
(C6, built 2026-07-31; until then that config block had no reader at all).
Both count independently and are meant to: env is the operator's knob, the
safety config is the editorial team's.
"""

import ipaddress
from typing import Final

from slowapi import Limiter

from boerdi.settings import RATE_LIMIT_AUS, get_settings

_OFF_TOKENS = RATE_LIMIT_AUS  # dieselben Wörter prüft ``Settings`` beim Start

# Stand-in fed to slowapi while the switch is off; see ``_chat_limit``.
_OFF_PLACEHOLDER = "1000000/second"


def peer_ip(request) -> str:
    """Real connection IP for rate limit + logs (port of ALT ``_peer_ip``)."""
    if get_settings().trust_forwarded_for:
        xff = request.headers.get("x-forwarded-for", "")
        if xff.strip():
            return xff.split(",")[0].strip()
    try:
        return (request.client.host if request.client else "") or ""
    except Exception:
        return ""


def drossel_schluessel(request) -> str:
    """Der Schlüssel der Drosselung: :func:`peer_ip`, IPv6 aber als /64-Netz (Paket 19, M-4).

    Ein Anschluss bekommt meist ein ganzes /64 — mit der einzelnen Adresse als Schlüssel hätte
    jeder Aufruf einen eigenen Topf. IPv4 in IPv6 (``::ffff:1.2.3.4``) zählt als IPv4.
    ``peer_ip`` selbst bleibt unverändert: die Logs nennen die echte Adresse.
    """
    ip = peer_ip(request)
    try:
        adresse = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if isinstance(adresse, ipaddress.IPv6Address):
        if adresse.ipv4_mapped is not None:
            return str(adresse.ipv4_mapped)
        return str(ipaddress.IPv6Network((adresse, 64), strict=False))
    return ip


def _limit_disabled() -> bool:
    return get_settings().rate_limit_chat.strip().lower() in _OFF_TOKENS


def _chat_limit() -> str:
    """Limit string for slowapi — never one that ``limits.parse_many`` rejects.

    slowapi has no "no limit" limit string. Handing it an unparseable value
    (``off``) made the PER-REQUEST parse in ``Limiter._check_request_limit``
    throw, and slowapi logs that at ERROR once per request
    (extension.py:596) — a production log with the limit disabled was
    unusable. Worse, that parse is what builds the ``Limit`` objects carrying
    ``exempt_when``, so it died before the off-switch above was ever
    consulted: "off" worked by accident, as a side effect of the failure.

    So when the switch is off we return a parseable placeholder and let
    ``exempt_when=_limit_disabled`` do the disabling for real — slowapi skips
    the limit before ``hit()``, so no bucket is touched and (with
    ``view_rate_limit`` staying None) no X-RateLimit headers are emitted. The
    amount is absurdly high on purpose: should the exemption ever be dropped,
    the fallback is a practically unreachable limit, not a lockout.
    """
    if _limit_disabled():
        return _OFF_PLACEHOLDER
    return get_settings().rate_limit_chat


# storage_uri is deployment-static (read once at import); the limit VALUE and
# the off-switch are evaluated per request, so env/settings changes in tests
# take effect without rebuilding the limiter.
limiter = Limiter(
    key_func=drossel_schluessel,
    storage_uri=get_settings().rate_limit_storage_uri,
    headers_enabled=True,
)

# decorator for the public §5.1 endpoints (chat, stream, speech, history)
public_rate_limit = limiter.limit(_chat_limit, exempt_when=_limit_disabled)

#: TV-8 (Backend-Review 2, B3): ``/api/ui/strukturentwurf/vorschlag`` und ``…/redaktion`` rechnen
#: bis zu 1 MB je Teil um (0,2–0,3 s CPU je MB) — enger als die Zug-Routen. Das Widget meldet
#: einen Entwurf höchstens alle 2 s (``collection-tree.ts``, ``ENTPRELLUNG_MS``) — darunter.
STRUKTUR_JE_MINUTE: Final = 30


def _struktur_limit() -> str:
    """``RATE_LIMIT_CHAT`` und dazu höchstens :data:`STRUKTUR_JE_MINUTE` je Minute und Adresse."""
    if _limit_disabled():
        return _OFF_PLACEHOLDER
    return f"{get_settings().rate_limit_chat};{STRUKTUR_JE_MINUTE}/minute"


struktur_rate_limit = limiter.limit(_struktur_limit, exempt_when=_limit_disabled)


# ── Zug-Grenzen (Paket 19, Audit M-4 / Entscheid P19-E3) ───────────────
#
# Die vier Zug-Routen (``/api/chat``, ``/api/chat/stream``, ``/api/agent``, ``/api/agent/stream``)
# tragen eine eigene, im Studio einstellbare Grenze — je Stufe: ``anonymous`` und
# ``authenticated`` (``01-base/safety-config`` → ``turn_limits``, leer = ``RATE_LIMIT_CHAT``).
# Gezählt wird weiter je Route (slowapi: ``scope`` = Endpunkt) und je Stufe getrennt: die Stufe
# steht im Schlüssel, die Grenze liest slowapi je Anfrage aus ihm (``limit_value`` mit
# ``key``-Parameter). Sprach- und Verlaufs-Routen behalten ``public_rate_limit``.

ANONYM = "anonymous"
ANGEMELDET = "authenticated"


def zug_stufe(request) -> str:
    """``authenticated`` nur für eine vom MCP bestätigte Person im Zwischenspeicher der Anmeldung
    oder einen Zug der Anlage — sonst ``anonymous``. Die Form des Blocks allein zählt nie: ein
    gefälschter Block bekommt die Grenze der Anonymen. Der erste Zug einer Person zählt deshalb
    anonym (ihre Bestätigung entsteht erst im Zug); danach gilt sie ``POSITIV_S`` lang."""
    from boerdi.api.turn_auth import ACCESS_BLOCK_HEADER, ist_interner_zug  # zirkulär
    from boerdi.services.mcp.anmeldung import ist_bestaetigte_person

    if ist_bestaetigte_person(request.headers.get(ACCESS_BLOCK_HEADER)):
        return ANGEMELDET
    return ANGEMELDET if ist_interner_zug(request) else ANONYM


def zug_schluessel(request) -> str:
    """Stufe und Netz — z. B. ``anonymous:203.0.113.7`` oder ``authenticated:2001:db8::/64``."""
    return f"{zug_stufe(request)}:{drossel_schluessel(request)}"


def _grenze_der_stufe(stufe: str) -> str:
    from boerdi.services.config_loader import load_turn_limits  # Lader zieht viel nach

    return load_turn_limits().get(stufe) or get_settings().rate_limit_chat


def _zug_grenze(key: str) -> str:
    """Die Grenze für den Schlüssel aus :func:`zug_schluessel` — nie eine, die slowapi nicht
    parsen kann (siehe :func:`_chat_limit`)."""
    wert = _grenze_der_stufe(key.split(":", 1)[0])
    return _OFF_PLACEHOLDER if wert.strip().lower() in _OFF_TOKENS else wert


def _zug_aus(request) -> bool:
    return _grenze_der_stufe(zug_stufe(request)).strip().lower() in _OFF_TOKENS


# decorator for the four turn endpoints (chat, chat/stream, agent, agent/stream)
zug_rate_limit = limiter.limit(_zug_grenze, key_func=zug_schluessel, exempt_when=_zug_aus)
