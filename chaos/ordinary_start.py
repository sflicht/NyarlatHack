"""Ordinary Bard start identity. No wizard mode and no model call."""

import os
from pathlib import Path
import re

OPTIONS = (
    "name:ChaosReview,role:Brd,race:human,gender:male,align:neutral,"
    "pettype:dog,windowtype:tty,!news,!legacy,time,!splash_screen,"
    "!perm_invent,!autopickup"
)


# Leave every character choice but the name to tty_player_selection.
BROWSER_OPTIONS = "windowtype:tty,!news,!legacy,time,!splash_screen,!perm_invent,!autopickup,!mail,vt_tiledata"
OLD_NAME = "ChaosReview"  # browser games had only this name before --name
_NAME = re.compile(r"[A-Za-z][A-Za-z ']{0,22}[A-Za-z']")
_NAME_FILE = "hero-name"


def browser_options(name):
    return "name:" + name + "," + BROWSER_OPTIONS


def hero_name(asked, env, run_dir=None):
    """The browser hero's name: the run's own on restore, else asked, else login.

    The save file is keyed to it and the Understudy answers to it.
    """
    if run_dir is not None:
        try:
            kept = (Path(run_dir) / _NAME_FILE).read_text(encoding="ascii").strip()
        except FileNotFoundError:
            kept = OLD_NAME
        if asked not in (None, kept) or not _NAME.fullmatch(kept):
            raise ValueError("this run's hero has another name")
        return kept
    if asked is not None:
        if not _NAME.fullmatch(asked):
            raise ValueError("a name is 2 to 24 letters, spaces or apostrophes")
        return asked
    login = env.get("USER") or env.get("LOGNAME") or ""
    login = login[:1].upper() + login[1:]
    return login if _NAME.fullmatch(login) and login != "Root" else "Stranger"


def keep_name(run_dir, name):
    fd = os.open(
        Path(run_dir) / _NAME_FILE,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(name + "\n")


def reject_wizard_args(game_args):
    """Refuse debug/wizard tokens; ordinary play is not wizard mode."""
    lowered = [str(arg) for arg in game_args]
    if "-D" in lowered or "-debug" in lowered:
        raise ValueError("ordinary start refuses wizard mode")
    for index, arg in enumerate(lowered):
        if arg == "-u" and index + 1 < len(lowered):
            if lowered[index + 1].lower() == "wizard":
                raise ValueError("ordinary start refuses wizard mode")
        if arg.lower() in ("-uwizard", "--wizard"):
            raise ValueError("ordinary start refuses wizard mode")
