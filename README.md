# NyarlatHack

The Crawling Chaos is learning to be you. It says what you will do next.
Each time it's right, it learns that habit. When it knows enough, it calls
your name and comes for you, wearing your face. Prove it wrong and you keep
something it can't predict.

This is dNetHack with a director. The director sees only your public history.
The game decides what can happen, warns you first and records what reached you.

## Play in a browser

From the repository root on Debian or Ubuntu with Python 3.11 or newer,
install the build tools and build once.

```sh
sudo apt-get install bison flex build-essential libncurses-dev pkg-config liblua5.4-dev
make -j4 install CHAOS=1
```

Then start a game.

```sh
python3 -m chaos play --browser --name Runa
```

Use your own name. The Chaos will. Open the full link printed in the terminal. Keep that terminal running.
Stopping it with Ctrl-C, or losing the connection, saves your game.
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
   Your six quick actions stay in this browser.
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

### The Understudy

After a few dozen turns a voice like yours makes a prediction, such as *"You
will kill twice more with your spear."* The strip above the map counts along.
You have 120 steps to decide who you are.

- **Prove it right** and it learns that habit.
- **Prove it wrong** and you are **unforeseen**, up to three times over. When
  you're close to death beside an enemy, that buys you four moves while the
  world stands still.

| It learns | from you | and then |
| --- | --- | --- |
| your hand | opening doors | arrives right beside you |
| your stride | turning back on your own path | keeps up with you |
| your blow | killing up close with one weapon | carries that weapon and hits properly |
| your patience | waiting and searching | takes longer to wear down |
| your voice | reading, praying and zapping | shrugs off magic, and casts if your role does |
| your way out | going back up | follows you between floors |

With two habits it comes for you. Beat it and it forgets half, then returns
when it has three, then four. Beat it a third time and there is only one of
you. It waits a while for a hero worth being: level 3, then 5, then 8. In
between it practises on your enemies, and those kills are its own. It
calls your name before it comes, and it won't take you badly hurt. Resting
buys time, but resting is a habit too. Don't count on your pet: it can't tell
which of you is you.

Each visit is about something you really did: the kitten you left behind, the
jackal that nearly killed you. That decides when it steps out, how it plays the
scene and what it says in your voice. If you
[connect a model](docs/playtest-kit.md), the model writes the act from what it
saw. Without one, it chooses from hand-written acts.

It also remembers your last hero and how they died. If it was the one who
killed them, expect to hear about it. `--no-memory` plays a game that remembers
nothing and leaves nothing behind.

### Everything else

The first omen is harmless. When the echo hound appears, keep it in
sight and tap **Bargain** (or `#chat` and then `.`). You can decline for
free. Try moving one square away and straight back before asking again.

You may also dream of a **Night Market**. Its stalls sell real help, from a
map of the floor to a full recovery, and they want to be paid in habits: the
cobbler gives you speed if he may teach the Understudy your stride. Walking
away is free. If you trade often enough, listen for a child in the empty
market, holding something of yours. Once the Understudy is gone, the stalls
settle for a little Sanity.

Going deeper gives the Chaos more chances to intervene, starting at
depth 10. Returning to the same floor buys it nothing. Whistles, fountains,
hunger, wards and doors can still change. The browser's
last screen tells you **what watched you**, and which of your own habits drew
it. In a terminal, answer yes when the game asks.

At low Sanity, or while a rule is active, what you hear may slip. If you
doubt what you just read, **Text** shows the original screen. You can turn
off **Dream distortions** under **Keys**.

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
