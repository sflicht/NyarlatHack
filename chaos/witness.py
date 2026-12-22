"""What the Chaos saw the hero do, in plain words (NGPL).

src/chaos_witness.c notes particulars the player was shown: `killed`, a jackal,
with a naginata. This turns the rows into short sentences without a subject,
so that the same words can go to a model, onto a page in the hero's own hand
and into the last screen: "left a little dog behind on the first floor".
"""

import re

ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
# How much it says about someone. Zero is told but never what an act is about.
WEIGHT = dict(
    died=10, starved=9, betrayed=9, lost=8, left=8, bled=8, murdered=7, ran=7, robbed=7, prayed=6, caught=5,
    went=5, read=4, drank=4, zapped=4, stood=3, ate=3, used=2, killed=2, reached=0,
)  # fmt: skip
PLACES = dict(fountain="at", sink="at", throne="before", altar="before", grave="on")


def a(name):
    if name == "double":  # there is only one
        return "the double"
    if not name or name[0].isupper() or name.startswith("pair of"):
        return name
    return ("an " if name[0] in "aeiou" else "a ") + name


def _killed(what, how):
    if how in ("bare hands", "from a distance"):
        return what + (" with " + how if how == "bare hands" else " " + how)
    return what + " with " + a(how) if how else what


def sentence(did, it, how=""):
    """The deed itself, without its floor. None for one nobody would tell."""
    if did == "killed":
        return "killed " + _killed(a(it), how)
    if did == "betrayed":
        return "killed " + _killed("a tame " + it, how)
    if did == "murdered":
        return "killed " + _killed("a peaceful " + it, how)
    if did == "robbed":
        return "let someone else kill " + a(it)
    if did == "bled":
        return "nearly died fighting " + a(it) if it else "nearly died"
    if did == "died":
        return "died fighting " + a(it) if it else "died"
    if did == "starved":
        return "starved to death"
    if did == "ran":
        return "fled from " + a(it) + ", badly hurt"
    if did == "left":
        return "left " + a(it) + " behind"
    if did == "caught":
        return "got caught in " + a(it)
    if did == "stood":
        if it in PLACES:
            return "stood " + PLACES[it] + " " + a(it)
        return "went into " + a(it)
    if did == "went":
        return dict(hungry="went hungry").get(it, "grew " + it)
    if did == "prayed":
        return "prayed" + (", close to death" if how else "")
    if did in ("lost", "read", "drank", "zapped", "used", "ate"):
        return did + " " + a(it)
    return None


class Witness:
    def __init__(self):
        self.hero = ""
        self.notes = []  # oldest first; a repeat only counts up
        self.floor = self.before = ""
        self.now = {}

    def note(self, event):
        kind, detail = event.get("event"), event.get("detail", "")
        vitals = event.get("vitals") or {}
        hp, most = vitals.get("hp"), vitals.get("hp_max")
        if hp is not None:
            self.now = dict(turn=event.get("turn", 0), health=f"{hp} of {most}")
        if kind == "pray" and event.get("phase") == "attempt" and most:
            return self._add(event, "prayed", "", "low" if hp * 7 <= most else "")
        if kind != "witnessed":
            return None
        did, it, how = (detail.split(":") + ["", ""])[:3]
        if did == "began":
            self.hero = (how + " " + it).strip()
        elif how == "corpse":
            return self._add(event, did, it + " corpse", "")
        elif did == "reached":
            deep = int(it)
            level = ORDINALS[deep - 1] + " floor" if deep <= len(ORDINALS) else "deep"
            self.before, self.floor = self.floor, level
            return self._add(event, did, level, how)
        else:
            return self._add(event, did, it, how)
        return None

    def _add(self, event, did, it, how):
        text = sentence(did, it, how)
        if did == "reached":
            text = "reached the " + it if it != "deep" else "went very deep"
            text += " of " + re.sub("^The ", "the ", how) if how else ""
        if text is None:
            return
        # A pet left behind is on the floor above, or below: the one before.
        floor = self.before if did == "left" else self.floor
        if did != "reached" and floor:
            text += " on the " + floor if floor != "deep" else " far below"
        for old in self.notes:
            if old["text"] == text:
                old["times"] += 1
                old["last"] = event.get("turn", 0)
                return
        self.notes.append(
            dict(
                turn=event.get("turn", 0),
                last=event.get("turn", 0),
                times=1,
                did=did,
                it=it,
                how=how,
                text=text,
            )
        )

    def best(self, limit=30):
        """The notes that say most, oldest first."""
        ranked = sorted(
            self.notes, key=lambda n: (WEIGHT[n["did"]], n["last"]), reverse=True
        )
        return sorted(ranked[:limit], key=lambda n: n["turn"])
