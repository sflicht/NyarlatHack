"""Pack the game's own 16px tiles for the browser, without an image library.

Original tiles by Warwick Allison and contributors (win/share/tile.doc,
dat/license). NyarlatHack palette, troubadour and forge, 2026-12-12.
"""

import re
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIDE, COLUMNS = 16, 32

# A–P, with the traditional transparent M (win/win32/winMS.h).
PALETTE = bytes.fromhex(
    "10131e 82d9e4 ffad56 d94b4e 4964b6 3d866e 9ad962 ffdf83"
    " bb7cc5 95502d d48142 f7ba8b 476c6c fff6db c2c1b2 708697"
)
BARD = """
MMMMMMMMMMMMHOMM
MMMMMMMDDAAHHMMM
MMMMMMDDDDHOMMMM
MMMMMDDDDHDDAMMM
MMMMMJJLLLJAMMMM
MMMMAJNLANLAMMHK
MMMMAAJLLLJAMKHA
MMMMDDHHHHDDKAMM
MMMDDPDHHDLKAMMM
MMDDPAKKKHKPAMMM
MDDDJLCHAHKAAMMM
MDDDAJHCHKKAMMMM
MDDAAPAKKAPAMMMM
MDAAAJJAJJJAMMMM
MMMMAKAAAKKAAMMM
MMMMAAAAMAAAAMMM
""".split()

FORGE = """
MMMMMMMAAAAMMMMM
MMMMMMAOOOPAMMMM
MMMMMMAOPPPAMMMM
MMMMMAOPPOOPAMMM
MMMMAOPPOOPPPAMM
MMMAOOPAAAAOPPAM
MMAOPAAAMMAAPOAM
MMAOPAMMDAMAAOAM
MMAPOAMDCDMAAPAM
MMAPPADCHCDMAOAM
MMAOADCHNHCDAPAM
MMAPPPPPPPPPPPAM
MMAOOPPPOPPOOPAM
MMAOPPOOPOOPPPAM
MMAAAAAAAAAAAAAM
MMMMMMMMMMMMMMMM
""".split()

# The supplied terrain art predates dNetHack's extra terrain types. Match its
# order to enum names in rm.h so a new floor type cannot shift every stair.
TERRAIN = """
stone vwall hwall tlcorn trcorn blcorn brcorn crwall tuwall tdwall tlwall trwall
ndoor vodoor hodoor vcdoor hcdoor bars tree deadtree litroom corr litcorr
upstair dnstair upladder dnladder altar grave throne sink fountain pool ice lava
vodbridge hodbridge vcdbridge hcdbridge air cloud water
arrow_trap dart_trap falling_rock_trap squeaky_board bear_trap land_mine
rolling_boulder_trap sleeping_gas_trap rust_trap fire_trap pit spiked_pit hole
trap_door teleportation_trap level_teleporter magic_portal web statue_trap
magic_trap anti_magic_trap polymorph_trap
""".split()


def _png(tiles: list[list[str]]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data))
        )

    width = COLUMNS * SIDE
    pixels = bytearray()
    indices = bytes.maketrans(b"ABCDEFGHIJKLMNOP", bytes(range(16)))
    for start in range(0, len(tiles), COLUMNS):
        for row in zip(*tiles[start : start + COLUMNS], strict=True):
            pixels.append(0)  # PNG row filter: none
            pixels.extend(
                "".join(row).ljust(width, "M").encode("ascii").translate(indices)
            )
    height = len(pixels) // (width + 1)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", PALETTE)
        + chunk(b"tRNS", b"\xff" * 12 + b"\x00")
        + chunk(b"IDAT", zlib.compress(pixels))
        + chunk(b"IEND", b"")
    )


def build_atlas() -> tuple[bytes, dict[str, int]]:
    """Index the atlas by TTY vt_tiledata ID (tN), symbol, or named UI key."""
    tiles = [BARD]

    def read(name: str) -> dict[str, int]:
        ids: dict[str, int] = {}
        source = (ROOT / "win/share" / f"{name}.txt").read_text()
        # Labels and numbers can repeat. A header even runs into a closing }.
        for entry in source.split("# tile ")[1:]:
            label, data = entry.split("{")
            rows = data.strip().removesuffix("}").split()
            if len(rows) != SIDE or any(not re.fullmatch("[A-P]{16}", r) for r in rows):
                raise ValueError(f"Malformed {name} tile {label.strip()}")
            ids.setdefault(
                label.partition("(")[2].strip().removesuffix(")"), len(tiles)
            )
            tiles.append(rows)
        return ids

    monsters, objects = read("monsters"), read("objects")
    first = len(tiles)
    other = read("other")
    terrain = {key: first + i for i, key in enumerate(TERRAIN)}
    terrain["forge"] = len(tiles)
    tiles.append(FORGE)
    # Reuse the old art for dNetHack's ground and visibility variants.
    for key, base_tile, colors, variant in (
        ("drkroom", "litroom", "P", "A"),
        ("brightrm", "litroom", "P", "N"),
        ("litgrass", "litroom", "P", "G"),
        ("drkgrass", "litroom", "P", "F"),
        ("litsoil", "litroom", "P", "K"),
        ("drksoil", "litroom", "P", "J"),
        ("litsand", "pool", "EN", "KH"),
        ("drksand", "pool", "EN", "JK"),
        ("puddle", "pool", "EN", "PB"),
        ("fog", "cloud", "OP", "NO"),
        ("dust", "cloud", "OP", "LJ"),
    ):
        terrain[key] = len(tiles)
        tint = str.maketrans(colors, variant)
        tiles.append([row.translate(tint) for row in tiles[terrain[base_tile]]])
    for key in ("upstair", "dnstair", "upladder", "dnladder"):
        terrain["br" + key] = terrain[key]
    index = {
        "hero": 0,
        "pet": monsters["little dog"],
        "hound": monsters["jackal"],
        "floor": terrain["litroom"],
        "wall": terrain["vwall"],
        "door": terrain["vcdoor"],
        "corridor": terrain["corr"],
        "up": terrain["upstair"],
        "down": terrain["dnstair"],
        "@": monsters["human"],
        "d": monsters["dog"],
        "I": monsters["invisible monster"],
        ".": terrain["litroom"],
        "|": terrain["vwall"],
        "-": terrain["hwall"],
        "<": terrain["upstair"],
        ">": terrain["dnstair"],
        "#": terrain["corr"],
        "{": terrain["fountain"],
        "}": terrain["pool"],
        "_": terrain["altar"],
        # Objects encode color in the glyph and appearances are shuffled.
        # Use the *visible class* only, never a guessed item identity.
        "$": objects["gold piece"],
        "!": objects["ruby / gain ability"],
        "?": objects["unlabeled / blank paper"],
        "+": objects["parchment / dig"],
        "/": objects["oak / nothing"],
        "%": objects["food ration"],
        "(": objects["bag / sack"],
        ")": objects["long sword"],
        "[": objects["chain mail"],
        "=": objects["gold / teleport control"],
        '"': objects["spherical / amulet of life saving"],
        "*": objects["red / ruby"],
        "`": objects["boulder"],
        "0": objects["heavy iron ball"],
    }

    # make install generates both files. Glyph IDs are NOT the numbers printed
    # in the tile headers. In particular, compiled-out monsters leave holes.
    source = (ROOT / "src/tile.c").read_text()
    glyphs = source.split("{", 1)[1].split("}", 1)[0].strip().rstrip(",").split(",")
    limits = dict(re.findall(r"#define MAX(\w+)TILE (\d+)", source))
    pm = (ROOT / "include/pm.h").read_text()
    by_name = dict(re.findall(r"#define\s+PM_(\w+)\s+(\d+)", pm))
    monsters["bard"] = index["hero"]
    for name, tile in monsters.items():
        key = re.sub("[^A-Z]", "_", name.upper())
        if key in by_name:
            index[f"t{int(glyphs[int(by_name[key])])}"] = tile
    index[f"t{limits['MON']}"] = index["I"]
    # display.h ends the glyph table with WARNCOUNT warnings. The first one
    # shares its '0' character with an iron ball.
    warnings = [tile for key, tile in other.items() if key.startswith("warning ")]
    for glyph, tile in zip(glyphs[-len(warnings) :], warnings, strict=True):
        index[f"t{int(glyph)}"] = tile

    base = int(limits["OBJ"]) + 1
    symbols = re.findall(r"^\s*S_(\w+)\b", (ROOT / "include/rm.h").read_text(), re.M)
    for i, key in enumerate(symbols):
        if key in terrain:
            index[f"t{base + i}"] = terrain[key]
    walls = re.findall(r"glyph2tile\[i\] = (\d+) \+ i -", source)
    for start, branch in zip(
        walls, ("mine", "gehennom", "knox", "sokoban"), strict=True
    ):
        for i in range(11):
            index[f"t{int(start) + i}"] = other[f"sub {branch} walls {i}"]

    return _png(tiles), index
