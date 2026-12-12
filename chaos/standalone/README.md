# Echoes in the standalone browser game

Choose a role, roll a random character or start a human Troubadour.
Pet preference applies where the role allows it. Save each character
separately in this browser. Choose **Save** before leaving or updating the
game. An unexpected reload offers **Continue**. The game replays inputs
since the last save and checks each prompt before handing control back.
A different build may fail that check. Clearing site data removes both
the save and the recovery record. Neither travels to another browser.

## Dream again

The game remembers one turning point, even across manual saves. It starts
with the echo hound. A later market offer replaces that memory. Reaching
the Astral Plane fixes it at your first playable turn there.

After a run ends, **Dream again** gives you 64 turns to change your mind.
Offer the Amulet at the right altar and you earn **Counterfeit ascension**.
The original ending and score stand. **Wake**, death or trying to save
ends the dream. Keep the turn counter visible. Without it the dream ends
early. The latest finished dream stays under **Saved games** until
another replaces it. If storage runs short the real save takes priority.

### Start on depth 25

Open the private Site with `#hilda` at the end of the address and choose
**Play Hilda**. This is the playtester's dwarf Valkyrie on turn 8,144
after Medusa. Read **Echoes** to see her deals. Her progress has its own
slot. Reopening the link resumes that slot. After she dies the link lets
you start from Medusa again. Self-hosted builds need the optional
`web/hilda.bin` from the Site's source download for this shortcut.

## The Night Market

The Chaos remembers which paths you retrace, your fights, your prayers
and the doors you try. Each offer tells you the price before you choose.
Pay 4 Sanity or walk away for free. After two purchases, the child can
offer 8 Sanity back if you let it call out to the entire floor.
**Echoes** shows what you did and which offers you took.

The worker runs the game in your browser. When the engine pauses for input,
the director reads public events and can propose a trade, a temporary
rule or one object. C decides whether to admit it. Seeing a curio warning
doesn't mean the object is on this floor. The placement window ends after
depth 5. Saves include the original Lua and event stream.

| What happened | What can come back |
| --- | --- |
| The hound became a pet | Hound's Heel records a Sanity mark. Its second use rewards returning to or below the mark. |
| The hound died | Red Tally rewards alternating odd and even Sanity. |
| The hunt expired | Loose End catches you if you still have the same Sanity as at the previous use. |
| You heard a whistle and changed levels without an active hunt | Afterbell responds to Insight. |

The final note can remember a **different** action. Say you prayed with
93 Sanity and later found Hound's Heel. Its first two notes follow the
heelprint. The last one names the turn you prayed. At 90 it asks for +2.
At 94 it asks for −1. At 93 it asks for zero. Inspect before you use it.

The four sources were written and tested during development. At runtime
the director can compose a last note with only a fixed word and bounded
integers from the event log. There is no service call. A kill attempt, a
blocked drink and an interrupted whistle supply no such memory. New offline terminal games use the same trade selection rules.

## Build and test

The private Site's **Keys → Game credits → Browser source and build
instructions** provides the complete port, including the engine patches,
Lua 5.4.7, the data generator and both Emscripten builds. Extract it and
follow its README. To refresh a matching checkout's scripts and pack from
this repository, run these commands here before building that checkout.

```sh
python3 chaos/standalone/assemble.py /path/to/NyarlatHack/web
node --test tests/chaos/browser_*.mjs
```

Use the matching HTML and engine. The worker chooses native stack switching
when available. Other browsers get the same engine built with Asyncify.
Only the player input call can suspend. Lua and the shadow trial stay
synchronous. Legacy saves keep their original pursuit script.
