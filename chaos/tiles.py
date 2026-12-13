"""Pack the game's own 16px tiles for the browser, without an image library.

Original tiles by Warwick Allison and contributors (win/share/tile.doc,
dat/license). NyarlatHack palette, troubadour, forge and objects, 2026-12-13.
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


# The old art file is ordered by class (include/objclass.h). The same
# description can occur in several classes, even with the same effect.
_SECTIONS = {
    "wooden / adornment": 4,
    "warped / amulet of drain resistance": 5,
    "large box": 0,
    "ruby / gain ability": 8,
    "ZELGO MER / enchant armor": 9,
    "parchment / dig": 10,
    "glass / light": 11,
    "gold piece": 0,
    "white / dilithium crystal": 13,
    "boulder": 0,
}

# Other dNetHack appearances that share a silhouette with older art.
_SHAPES = {
    "ball": "heavy iron ball",
    "chain": "iron chain",
    "cloak": "leather cloak",
    "jacket": "leather jacket",
    "box": "large box",
    "lantern": "brass lantern",
    "saber": "silver saber",
    "buckler": "small shield",
    "shield": "large shield",
    "round shield": "large round shield",
    "polished shield": "polished silver shield",
    "skull cap": "iron skull cap",
    "helm": "visored helmet",
    "helmet": "crested helmet",
    "hat": "fedora",
    "gauntlets": "riding gloves",
    "gloves": "old gloves",
    "shoes": "walking shoes",
    "boots": "jackboots",
    "sword": "long sword",
    "shortsword": "short sword",
    "longsword": "long sword",
    "blade": "runed black blade",
    "polearm": "single-edged polearm",
    "poleaxe": "angled poleaxe",
    "hammer": "war hammer",
    "bolt": "crossbow bolt",
    "pick": "pick-axe",
    "stick": "club",
    "armor": "plate mail",
    "dress": "robe",
    "clothes": "ruffled shirt",
    "capelet": "tattered cape",
    "kit": "tinning kit",
    "jelly": "lump of royal jelly",
    "component": "gear",
    "massive stone crate": "crate",
    "gurney": "bed",
    "massive chunk of meat": "huge chunk of meat",
    "severed hand": "old gloves",
    "fossil": "statue",
    "writing desk": "chest",
    "cane": "staff",
    "shackles": "iron chain",
    "fighting gloves": "fencing gloves",
    "hand wraps": "old gloves",
    "segmented whip": "bullwhip",
    "hook": "iron hook",
    "rod": "staff",
    "spike": "dart",
    "pellet": "ingot",
    "sword hilt": "lightsaber",
    "broadsword hilt": "beamsword",
    "long grip": "double lightsaber",
    "daggers": "dagger",
    "stake": "dart",
    "fang of apep": "worm tooth",
    "cleaver": "axe",
    "saw": "knife",
    "whip-saw": "bullwhip",
    "double-bladed weapon": "two-handed sword",
    "clawed hand": "old gloves",
    "beast crusher": "club",
    "greatclub": "club",
    "wagon wheel": "gear",
    "bar": "iron bar",
    "beast cutter": "flail",
    "set of chain-sticks": "flail",
    "viperwhip": "bullwhip",
    "bestial claw": "old gloves",
    "katar": "dagger",
    "handgun": "device",
    "gun": "tube",
    "handmirror": "looking glass",
    "bracer": "riding gloves",
    "lozenge": "ingot",
    "disks": "circular blade",
    "firework": "bamboo arrow",
    "parasitic insectoid": "brainroot",
    "green bowl": "green bowel",
    "fish bowl": "glass orb",
    "headscarf": "towel",
    "band": "belt",
    "plate": "black runed plate mail",
    "toga": "robe",
    "suit": "ruffled shirt",
    "giant sea anemone": "lion skin",
    "undershirt": "T-shirt",
    "waistcloth": "towel",
    "wrapping": "mummy wrapping",
    "disk": "circular blade",
    "contraption": "gear",
    "strange shell": "spheroid",
    "bottle": "vial",
    "ebon pane": "blindfold",
    "gilled jellyfish": "brainroot",
    "white box with a yellow fiddly bit": "device",
    "mold": "ingot",
    "cube": "crate",
    "effigy": "doll",
    "milky gemstone": "glass orb",
    "tarnished triple goat-head": "skull",
    "mechanism": "gear",
    "tubes": "tube",
    "brick": "rune",
    "sheath": "lightsaber",
    "parasite": "worm tooth",
    "exoskeleton": "crysknife",
    "pill": "candy bar",
    "mass of stuff": "strange object",
    "sheaf of hay": "bag",
    "scrap": "ingot",
    "android": "doll",
    "gynoid": "doll",
    "rope of entangling": "leash",
    "bands": "belt",
    "wire": "iron chain",
    "double-bitted axe": "double-headed axe",
    "wide conical hat": "conical hat",
    "wide-brimmed conical hat": "conical hat",
}


# Tiny initials on scrolls. Only the printed label determines the ink.
_INITIALS = {
    "A": "25755",
    "D": "65556",
    "E": "74647",
    "F": "74644",
    "G": "34553",
    "H": "55755",
    "J": "11152",
    "K": "55655",
    "L": "44447",
    "N": "57775",
    "P": "65644",
    "R": "65655",
    "S": "34216",
    "T": "72222",
    "V": "55552",
    "X": "55255",
    "Y": "55222",
    "Z": "71247",
}


def _appearances(
    source: str, art: dict[tuple[int, str], int], tiles: list[list[str]]
) -> dict[str, int]:
    # Each row is keyed by the *visible* description, after shuffling. Never
    # look up the effect after the slash in an old tile label.
    def variant(base: int, old: str, new: str) -> int:
        change = str.maketrans(old, new)
        tiles.append([row.translate(change) for row in tiles[base]])
        return len(tiles) - 1

    for group, pairs in {
        4: {"black": "black onyx", "boring": "steel"},
        5: {"convex": "concave", "pentagonal": "hexagonal", "oblong": "oval"},
        8: {"dimly-shining": "sparkling", "aureate": "golden"},
        10: {
            "storm-hued": "dark blue",
            "snakeskin": "mottled",
            "acid green": "light green",
            "flame-red": "red",
            "snow white": "white",
            "ocean blue": "turquoise",
            "fuchsia": "magenta",
            "spiralbound": "thick",
            "ebony": "ragged leather",
        },
        11: {"obsidian": "ebony", "dragon-bone": "marble"},
        13: {
            "brilliant blue": "blue",
            "pink": "violet",
            "black-flawed white": "white",
            "gray-flawed white": "white",
        },
    }.items():
        for name, target in pairs.items():
            art[group, name] = art[group, target]
    for group, name, shape in (
        (4, "black signet", "signet"),
        (5, "teardrop", "amulet"),
        (5, "cardioid", "amulet"),
        (13, "silver", "ingot"),
        (13, "silvery metal", "ingot"),
        (13, "ingot", "ingot"),
        (13, "eye", "eyeball"),
        (13, "crystal", "glass orb"),
    ):
        art[group, name] = art[0, shape]
    for name, shape, old, new in (
        ("black torch", "torch", "DCHN", "PEBI"),
        ("lime spheroid", "spheroid", "FGB", "FGH"),
        ("red tube", "tube", "OPN", "DCN"),
        ("runed candle", "candle", "NO", "BI"),
        ("black faceless robe", "robe", "NO", "PA"),
        ("smoky violet faceless robe", "robe", "NO", "IE"),
        ("big chest with 10 keyholes", "chest", "JKC", "PEB"),
        ("golden arrow", "silver arrow", "DN", "HN"),
    ):
        art[0, name] = variant(art[0, shape], old, new)
    for color, pigment in zip(
        "black blue orange gold red green purple".split(), "AECHDGI", strict=True
    ):
        art[20, color + "-eyed coin"] = variant(art[0, "eye coin"], "B", pigment)
    for color, pigment in zip(
        "blinding cerulean verdant crimson".split(), "NBGD", strict=True
    ):
        art[18, color + " glyph"] = variant(art[0, "rune"], "IB", pigment + "N")
    for name, colors in (("black", "AA"), ("dark", "JA"), ("murky", "FA")):
        art[8, name] = variant(art[0, "night flask"], "BA", colors)

    result = {}
    for number, group, name in re.findall(
        r"(\d+), /\* appearance (\d+) (.+) \*/", source
    ):
        if "t" + number in result:
            continue
        kind = int(group)
        tile = art.get((kind, name))
        if kind == 9 and name[0] in _INITIALS:
            tile = len(tiles)
            rows = tiles[art[0, "scroll"]].copy()
            for y, bits in enumerate(_INITIALS[name[0]], 5):
                ink = "".join("A" if int(bits) & mask else "L" for mask in (4, 2, 1))
                rows[y] = rows[y][:6] + ink + rows[y][9:]
            tiles.append(rows)
        elif tile is None and kind == 18:
            tile = art[0, "rune"]
        elif kind == 21:
            tile = art[0, "belt"]
        elif kind not in _SECTIONS.values() and tile is None:
            for i in [0, *(m.end() for m in re.finditer("[- ]", name))]:
                part = name[i:]
                tile = art.get((0, _SHAPES.get(part, part)))
                if tile is not None:
                    break
        if tile is not None:
            result["t" + number] = tile
    return result


def build_atlas() -> tuple[bytes, dict[str, int]]:
    """Index the atlas by TTY vt_tiledata ID (tN), symbol, or named UI key."""
    tiles = [BARD]
    art: dict[tuple[int, str], int] = {}

    def read(name: str) -> dict[str, int]:
        ids: dict[str, int] = {}
        group = 0
        source = (ROOT / "win/share" / f"{name}.txt").read_text()
        # Labels and numbers can repeat. A header even runs into a closing }.
        for entry in source.split("# tile ")[1:]:
            label, data = entry.split("{")
            rows = data.strip().removesuffix("}").split()
            if len(rows) != SIDE or any(not re.fullmatch("[A-P]{16}", r) for r in rows):
                raise ValueError(f"Malformed {name} tile {label.strip()}")
            title = label.partition("(")[2].strip().removesuffix(")")
            ids.setdefault(title, len(tiles))
            if name == "objects":
                group = _SECTIONS.get(title, group)
                art.setdefault((group, title.partition(" / ")[0]), len(tiles))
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
        # Class fallbacks for obscured items and pre-appearance games.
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

    art.update({(0, k): v for k, v in read("nyarlat").items()})
    index.update(_appearances(source, art, tiles))
    return _png(tiles), index
