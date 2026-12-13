"""Update the JavaScript and bundled Lua in a standalone browser source checkout."""

import json
from pathlib import Path
import shutil
import sys


def assemble(web: Path) -> None:
    here = Path(__file__).resolve().parent
    packs = here.parent / "packs"
    sources = [packs / "footsteps.lua", packs / "retrace.lua"]
    sources.extend(sorted((packs / "echoes").glob("*.lua")))
    pack = {p.stem: p.read_text(encoding="utf-8") for p in sources}
    source = (here / "director.js").read_text(encoding="utf-8")
    (web / "director.js").write_text(
        "const ECHO_PACK = " + json.dumps(pack, indent=2) + ";\n" + source,
        encoding="utf-8",
    )
    for name in ("screen.js", "run.js", "worker.js", "transport.js"):
        shutil.copyfile(here / name, web / name)
    for name in ("controls.js", "game.js", "map.js", "game.css", "commands.json"):
        shutil.copyfile(here.parent / "web" / name, web / name)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
