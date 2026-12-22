# Solo playtest

**Which move did you change because you thought something had learned
your habits?** Jot down the turn and your guess before seeing the answer.
If nothing stood out, that is useful too.

For offline tests, use the [recorded browser playtests](measurements/playtests/README.md).

## Start

[Build once and launch locally](../README.md#play-in-a-browser). To play
on a VPS from a laptop, forward the port when you connect, then run the
game there. Replace `your-vps` with your SSH destination.

```sh
ssh -L 8765:127.0.0.1:8765 your-vps
```

From the project root, choose one command. The first plays offline with the
built-in hound and hand-written Understudy acts. In the second a live model
writes both from what you do. It uses the existing Hermes login and can spend
xAI quota. Open the printed link on the laptop.

```sh
python3 -m chaos play --browser --name YourName
```

```sh
python3 scripts/hermes_play.py play --browser --name YourName --author-provider xai-oauth --author-model grok-4.7
```

The [Understudy](../README.md#the-understudy) is on by default. To play the
same build without it, put `NYARLATHACK_UNDERSTUDY=0` before the command.

To try the hand-written variation offline, start a fresh game with
`python3 -m chaos play --browser --haunt chaos/packs/retrace.lua`.
Try turning a corner, then walking back over your own prints. Does the
hound behave differently? Compare with an ordinary start.

The browser and fresh `--ordinary` games give the director a day,
with or without an author.
Explicit terminal backends and old M1 runs default to five minutes. Override with
`--max-runtime SECONDS`. The game can continue afterward.

Save with **Save → Yes**. Stopping the server (Ctrl-C, a closed SSH session
or a killed launcher) also saves a browser game. Keep the run directory and
the matching save.
Resume with the same launcher and `play --browser --reuse-run-dir /path/to/run`.
It remembers the author settings. A fresh start refuses to overwrite a save.

## After playing

At game over, the browser shows the game's account of what was allowed and
what you experienced. **Download chronicle** keeps a copy. A save is a pause, so it has no
chronicle. You can also recreate the page with
`python3 -m chaos chronicle /path/to/run --out game.html`.

<details>
<summary>Why might a model contribution be missing?</summary>

A configured author writes each of the Understudy's three acts, once you've
given it something to write about. A failed or late answer gets a hand-written
act instead. An author can also design a pursuit after you double back. A failed
request can leave you with the built-in hound. A separate request for a
curio needs at least 150 turns and enough history. Even an accepted curio
needs a new eligible floor before you can find it. Keep playing while the
author works. A launch warning about an unavailable author means you
should expect no model content.

The two `*-used.lua` files are copies of candidates. Both are written
before the final decision. `understudy-1.json` is the first act as played, and
`understudy-1-lane.json` says `published` if a model wrote it. In `events.jsonl`, look for `haunting` with
detail `accepted` for a spawned hound and `haunt_step` for a visible move.
A curio can be `admitted` well before it is `placed`. Check the finished
`reveal.json` for what reached you. To credit a model, match the candidate
to the source published by `haunt-lane.json` or `curio-lane.json`.

[100 paired games](measurements/hound-hunting/retrace.md) · [Design and decisions](proposals/model-authored-play.md).

</details>
