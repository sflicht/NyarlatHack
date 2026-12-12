# What the player noticed

On December 12, 2026 two testers saw the altered inventory in separate
games. Both mentioned doubting the first reading when the second looked
ordinary. A third tester played without the change. All three were agents
using a text harness with the browser engine and display functions. They
were asked to switch items and repeat searches. This tests the timing of
the reveal. It tells us very little about how often people will find it.

## Try it

In a new browser game, spend a dream, wake and advance a turn. In a quiet
room use **Commands → Count → 4 → Choose action → Search** three times.
Search once without a count. The second voice can only use an empty
message area. An echo hound sighting, an active Chaos rule or Sanity
below 35 can also let it speak without spending a dream.

In Chrome a troubadour alternated a flute and a whistle, ending on the
flute. On turn 19, opening inventory three times showed “our uncursed
wooden flute”, the ordinary description, then “I said ours.” Switching off
distortions restored the original. Selecting it still opened the flute
menu on turn 19. The observer matches a visible slot and description,
so two identical replacements in one slot can fool it.

## Checks

The final scripted run used 12 fresh human Samurai games, six on each
browser engine. Each tried three searches in a dream, woke, switched
items, saved, restored, switched back via the picker and checked inventory
four times. All 12 saw the same sequence across interrupted sessions.
Nine got three quiet batches of three searches and both lines. The other
three had 16 nonempty or interrupted attempts each. All 48 kept the game
messages with no counting voice.

Run `node --test tests/chaos/browser_*.mjs` for regression checks without
a game build. The automated tests use synthetic screens. The fresh games
and Chrome check above were separate.
