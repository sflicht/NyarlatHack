"""What drew a Night Market stall, in the player's own recorded deeds.

The browser shows this while the offer is open. `because()` in
src/chaos_reveal.c says the same thing after the game; tests hold them
together. Only public event rows are read, so nothing here can leak a secret.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
import json

STALLS = (
    "locksmith",
    "bird seller",
    "surgeon",
    "lamplighter",
    "tailor",
    "cobbler",
    "child",
)
PACTS = ("bound_cost", "bound_trail", "bound_ward", "befriended")


def _times(did: str, count: int) -> str | None:
    if count < 1:
        return None
    return f"you {did}" if count == 1 else f"you {did} {count} times"


def _deed(row: dict) -> str | None:
    event, detail = row.get("event"), row.get("detail")
    if event in ("kill", "backtrack", "read"):
        return event
    if event == "pray" and detail == "confirmed":
        return event
    if event == "haunting":
        if detail == "expired":
            return "lost_hunt"
        return "pact" if detail in PACTS else None
    if event == "observation":
        seen = row.get("observation") or {}
        if seen.get("stage") == "notice":
            return seen.get("operation")
    return None


def because(stall: int, deeds: Counter, vitals: dict) -> str | None:
    hp, hp_max = vitals.get("hp", 0), vitals.get("hp_max", 0)
    power, power_max = vitals.get("power", 0), vitals.get("power_max", 0)
    if stall == 1:
        return _times("opened a door", deeds["door_open"])
    if stall == 2:
        if deeds["whistling"]:
            return _times("whistled", deeds["whistling"])
        return "the hound came to your heel" if deeds["pact"] else None
    if stall == 3:
        if 0 < 2 * hp <= hp_max:
            return f"you were down to {hp} of {hp_max} health"
        return _times("prayed", deeds["pray"])
    if stall == 4:
        if power_max >= 6 and 3 * power <= power_max:
            return f"you were down to {power} of {power_max} power"
        return _times("read", deeds["read"])
    if stall == 5:
        if deeds["kill"] == 1:
            return "you killed something"
        return f"you killed {deeds['kill']} creatures" if deeds["kill"] else None
    if stall == 6:
        if deeds["backtrack"]:
            return _times("doubled back", deeds["backtrack"])
        return "a hound lost your trail" if deeds["lost_hunt"] else None
    return "you had paid it twice" if stall == 7 else None


def open_offer(lines: Iterable[str]) -> dict | None:
    """The market offer the player is answering now, or None.

    The engine writes the acknowledgment before it asks and the answer after,
    so an open offer is an accepted market row with no market result yet.
    """
    deeds: Counter = Counter()
    offer = None
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a row still being written
        if (deed := _deed(row)) is not None:
            deeds[deed] += 1
        if row.get("event") == "session" and row.get("detail") == "new":
            deeds.clear()
        elif row.get("event") == "ack" and row.get("status") == "accepted":
            if row.get("mutation") in ("ambient", "expectation", "script"):
                continue
            offer = None
            if row.get("mutation") == "night_market":
                stall = row["value"]
                offer = dict(
                    name=STALLS[stall - 1],
                    sanity=row["sanity"],
                    reason=because(stall, deeds, row.get("vitals") or {}),
                    collect=stall == 7,
                )
            deeds.clear()
        elif str(row.get("detail", "")).startswith("market:"):
            offer = None
    return offer
