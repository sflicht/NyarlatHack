# Solo playtest

**Which move did you change because you thought something had learned
your habits?** Jot down the turn and your guess before seeing the answer.
If nothing stood out, that is useful too.

## Start

[Build once and launch locally](../README.md#play-in-a-browser). To play
on a VPS from a laptop, forward the port when you connect, then run the
game there. Replace `your-vps` with your SSH destination.

```sh
ssh -L 8765:127.0.0.1:8765 your-vps
```

From the project root, choose one command. The first uses the built-in
hound with no author configured. The second uses the existing Hermes
login and can spend xAI quota. Open the printed link on the laptop.

```sh
python3 -m chaos play --browser
```

```sh
python3 scripts/hermes_play.py play --browser --author-provider xai-oauth --author-model grok-4.7
```

The browser gives the director a day by default. Terminal play uses
`--ordinary` and defaults to five minutes. Override either with
`--max-runtime SECONDS`. The game can continue afterward.

Save with **Save → Yes**. Keep the run directory and the matching save.
Resume with the same launcher and `play --browser --reuse-run-dir /path/to/run`.
It remembers the author settings. A fresh start refuses to overwrite a save.

## After playing

At game over, **Download chronicle** keeps the game's account of what
was allowed and what you experienced. A save is a pause, so it has no
chronicle. You can also recreate the page with
`python3 -m chaos chronicle /path/to/run --out game.html`.

<details>
<summary>Why might a model contribution be missing?</summary>

A configured author can design a pursuit after you double back. A failed
request can leave you with the built-in hound. A separate request for a
curio needs at least 150 turns and enough history. Even an accepted curio
needs a new eligible floor before you can find it. Keep playing while the
author works. A launch warning about an unavailable author means you
should expect no model content.

In the run directory, check `ordinary-choice.json` for configuration,
`haunt-lane.json` and `curio-lane.json` for requests, and
`haunting-used.lua` and `curio-used.lua` for admitted sources.
Compare with `events.jsonl` and the finished `reveal.json` before attributing
anything to the model. [Design and decisions](proposals/model-authored-play.md).

</details>
