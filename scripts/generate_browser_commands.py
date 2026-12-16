#!/usr/bin/env python3
"""Refresh the browser menu after changing dNetHack commands or bindings.

Run after the normal build, which supplies the generated headers. The Site
and the local browser play the same non-wizard, non-numpad configuration.
"""

import argparse
import ast
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "chaos/web/commands.json"


def preprocess(source):
    return subprocess.check_output(
        ["cc", "-std=gnu17", "-E", "-P", "-DCHAOS", "-DDLB", "-Iinclude", source],
        cwd=ROOT,
        text=True,
    )


def commands():
    cmd = preprocess("src/cmd.c")
    decl = preprocess("src/decl.c")
    table = cmd.split("struct ext_func_tab extcmdlist[] = {", 1)[1].split("};", 1)[0]
    pairs = re.findall(r'\{\s*"(.*?)",\s*("(?:[^"\\]|\\.)*")\s*,', table)
    entries = {name: json.loads(desc) for name, desc in pairs}
    if len(entries) != len(pairs) or len(entries) != table.count('{"'):
        raise ValueError("Check the command table format or duplicated command names")
    del entries["explore_mode"]  # enter_explore_mode is disabled even though listed.

    # rhack() handles movement and command prefixes before ordinary bindings.
    moves = re.search(r'const char (?:sdir|qykbd_dir)\[\] = "(.*?)><";', decl)[1]
    misc = re.search(r"char misc_cmds\[\] = \{([^}]+)\}", decl)[1]
    prefixes = "".join(ast.literal_eval("[" + misc + "]"))
    if moves != "hykulnjb" or prefixes != "gGFmM\x1b\x01":
        raise ValueError("Update the direction pad and prefixes in chaos/web")
    reserved = set(moves + moves.upper() + " " + prefixes)
    reserved.update(chr(ord(c) & 31) for c in moves)
    bindings = cmd.split("\ninit_bind_list(void)\n{", 1)[1].split("\n}", 1)[0]
    keys = {}
    for expr, name in re.findall(r'bind_key\((.+),\s*"(.*?)"\s*\);', bindings):
        if name not in entries:
            continue
        key = ast.literal_eval(re.search(r"'(?:\\.|[^'])+'", expr)[0])
        if "0x1f" in expr:
            key = chr(ord(key) & 31)
        elif "128" in expr or "0x80" in expr:
            key = chr(ord(key) | 128)
        elif not expr.startswith("'"):
            raise ValueError(expr)
        if key not in reserved:
            keys[key] = name
    preferred = {}
    for key, name in keys.items():
        if name not in preferred or 32 <= ord(key) < 127:
            preferred[name] = key
    return [
        {"name": name, "description": entries[name], "key": preferred.get(name)}
        for name in sorted(entries)
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    rows = (json.dumps(row, separators=(",", ":")) for row in commands())
    content = "[\n" + ",\n".join(rows) + "\n]\n"
    if parser.parse_args().check:
        if OUTPUT.read_text() != content:
            raise SystemExit("Run python3 scripts/generate_browser_commands.py")
    else:
        OUTPUT.write_text(content)
