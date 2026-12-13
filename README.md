# NyarlatHack

Double back in a dungeon and something may start walking your old route.
Can you tell what gave you away? This is dNetHack with a director called
the Crawling Chaos. It sees your public history. The game decides what can
happen, warns you first and records what actually reached you.

## Play in a browser

From the repository root on Debian or Ubuntu with Python 3.11 or newer,
install the build tools and build once.

```sh
sudo apt-get install bison flex build-essential libncurses-dev pkg-config liblua5.4-dev
make -j4 install CHAOS=1
```

Then start a game.

```sh
python3 -m chaos play --browser
```

Open the full link printed in the terminal. Keep that terminal running.
The server listens only on `127.0.0.1:8765`. The link controls your game.
For remote play or an optional live model, see the [solo playtest guide](docs/playtest-kit.md).

1. Use **Choose a role** to see all 22 roles. The game offers only compatible
   races, genders and alignments. **Quick start** takes a human Troubadour
   straight to inheritance. **Random character** lets the game decide.
   Press **Continue** or Space to read the opening messages.
2. Tap to step or tap your character to look underfoot. Hold a known tile
   until it lights up, then release to travel. Drag to pan, pinch to zoom,
   or tap **Center** to return to your character. **Map** fits explored rooms.
3. Tap **Edit**, select a slot, choose a command and tap **Done**.
   Each character on the hosted Site keeps six quick actions in this browser.
   **# Commands** suggests three more from recent choices and visible clues.
   Find **Untrap**, **Down** and **Up** under **Common**, or search by name.
   To search ten times, choose **Count**, enter 10, then tap **Search**.
4. Tap **Inventory**, then an item to see its actions. Or tap **Apply**
   and choose a tool. **Keys** opens the keyboard. **Text** shows the
   original screen.
5. **Save** and confirm before leaving. Closing a tab just disconnects it.
   Reopen the link to reconnect. After saving, the terminal prints the
   exact command to resume. The browser keeps run data in `dnethackdir`.

```sh
python3 -m chaos play --browser --reuse-run-dir /path/to/run
```

Prefer a terminal? Use `--ordinary` in place of `--browser`. Both run the
same game and work offline with no provider configured. The map and inventory
share [tiles](win/share/tile.doc) for visible appearances. A bag looks the
same whether it's a sack or a bag of holding. Unmapped creatures and terrain
may appear as symbols.

Search **# Commands** for **improve** or **enhance** to check skills. Practice
by using a skill and gain levels to earn slots. Tap an eligible skill to advance it.

## What changed in the dungeon

The first omen is harmless. When the echo hound appears, keep it in
sight and tap **Bargain** (or `#chat` and then `.`). You can decline for
free. Try moving one square away and straight back before asking again.

In the [standalone browser edition](chaos/standalone/README.md), **Echoes**
shows your Sanity and the turns you remember. The way the hunt ends can
change a whistle you find downstairs. Its last note may remember what
your Sanity was when you prayed, drank or whistled.

Keep doubling back and you may dream of a cobbler selling you the steps
you took twice. He wants 4 Sanity for 40 turns of speed. Walking away
is free. If you trade often enough, listen for a child in the empty
market. The child has your voice.

Going deeper gives the Chaos more chances to intervene, starting at
depth 10. Returning to the same floor buys it nothing. Whistles, fountains,
hunger, wards and doors can still change. At game over, answer yes to
**what watched you** or download the browser chronicle to see what happened.

In the standalone game, open **Echoes → Spend my dream** to play up to
64 turns and wake back at this one. Take a step in the dream. Wake and
wait instead. Watch the square where you would have been.

You can save that dream for the Astral Plane and race your double to
the altar. Or keep it until the end and use **Dream again** to revisit
one turning point. Only your waking character can win.

After the Chaos has seen you, try breaking a habit. If you doubt what
you just read, **Text** shows the original screen. You can turn off
**Dream distortions** under **Keys**.

[The first haunting](docs/milestone2.md) · [Whistles and fountains](docs/next-use-ordinary.md) ·
[Director and replay](chaos/README.md) · [Evidence and limits](docs/project-status.md)

## Verification

```sh
python3 -m unittest discover -s tests/chaos -p 'test_*.py' -v
```

For native checks follow the [clean checkout recipe](docs/quality-control.md#local-equivalents).
Keep the executable, `nhdat` and saves together. `CHAOS=0` builds stock
dNetHack. Decline any old-save deletion prompt and use the [matching build](docs/chaos-protocol.md).

## Lineage and licence

Forked from [dNAO](https://github.com/Chris-plus-alphanumericgibberish/dNAO)
at `a6f0a1c43` on `compat-3.26.0`. Game, tiles and additions are under the
[NetHack General Public License](dat/license). Retain upstream notices.
See the original [installation notes](README).
