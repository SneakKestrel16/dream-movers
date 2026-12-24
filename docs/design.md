# Design

The numbers live in `src/sim/sim.ts`, `src/sim/lodger.ts` and `src/sim/types.ts`. Difficulty for
people is a guess until a group has played; the bots in `tests/balance.mjs` only compare settings.

## A night

- Ten minutes, shown as eleven to seven. Pack 40 winks in the van, then ring the bell by it to
  finish, or stay for more. At seven the alarm rings and whatever is packed counts.
- Mr. Pim sleeps in the middle room. Five rooms stand round him, dealt out by the seed: kitchen,
  classroom, bathroom, stage, dentist. The kerb with the van is in front.
- Memories are worth 3 to 16 winks before scaling by crew size. Knocks chip winks off them.

## Stir

How lightly he sleeps, 0 to 100, shown by the eye at the top of the screen, his face, the light and
the music. Noise raises it; quiet lowers it, but never below a floor that climbs all night.

| Stir | What follows |
| --- | --- |
| any | Rooms trade places now and then, always while you blink. Everything inside goes along |
| 36, or 150 s in | The Lodger gets up |
| 30 to 92 | The light fades from the calm bake to the nightmare one |
| 100 | Night terror for 26 s: everything faster, then he settles to 45 |

## The Lodger

A lamp in a coat. He hears noise and walks to it, sees what his lamp lights, and carries small
strays back to the room they came from. He never goes outside.

- Crouching with your lamp off cuts how far he sees to 40%.
- Running outpaces him, but breath runs out. He follows for one second after losing sight of you.
- After a catch he is satisfied for 35 s; shake him off and you get 9 s of peace.
- Whoever he catches has 2.6 s to be saved: drop something heavy on him, or use a tool on him.

## Coming back wrong

Each catch adds one handicap until morning: tiny, upside down, back to front, squeaky.

## Tools

One each, from the rack. Every use adds to a tool's grudge, shown by its eyebrows. Above 30 it may
backfire, more likely the crosser it is, and feels better afterwards. Holding R says sorry.

| Tool | Use | Backfire |
| --- | --- | --- |
| The Belittler | Shrinks a memory (40 s), a friend, or the Lodger | You go tiny, or it grows |
| Gulp | Sucks things in, holds one, spits it out | Swallows a friend, or blows you backwards |
| Upsy-Daisy | Ties on a balloon; up to three a memory | You float |

## Settings

`src/settings.ts` holds every setting, its default and the key names; `main.ts` applies them and the
rest of the game reads `prefs`. Input is translated to actions named after their default keys, so
nothing past `src/game/input.ts` knows which key was pressed. Nothing here changes the rules: a
player with captions or toggled carrying plays the same night as everyone else.

- Someone whose system asks for reduced motion starts with less shaking, no head bob and steady lights.
- Captions list only sounds that tell you something (`CAPTIONS` in `src/game/round.ts`).

## Left out for now

Proximity voice (the sister game HUSH has it, over the same PeerJS links), spending winks between
nights, more dreamers, and gamepads or touch.
