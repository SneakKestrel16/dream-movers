# Art

The look is a stop-motion puppet film: felt, painted wood and brass, limbs posed twelve times a
second, light that was really traced.

## Rooms

`tools/blender/rooms.py` builds each room with `Kit` (`kit.py`), which records a physics shape next
to anything marked solid. A room is a 16 m square with a doorway in the middle of each side, so any
room fits any cell. Blender's Cycles then bakes its light twice, calm and nightmare, into two 2048
pixel maps, plus 108 light probes per room. `tools/encode.py` packs them.

The game (`src/render/surfaces.ts`) fades between the two bakes, adds the moving lamps, and lights
puppets and memories from the probes. Baked light is flat, so bumps borrow a direction from the
probes; reflections come from two photographs of each room taken at load.

## Everything else

- `tools/textures.py` paints 15 seamless surfaces. A material's name picks one: `felt_coat` is felt.
- `tools/blender/models.py` makes the cast; `bash tools/cast.sh` builds and packs it in about 25 s.
  Joints are named empties the game turns (`src/render/puppets.ts`).
- `tools/blender/bench.py` sews things onto curved bodies: `sew` lays a pocket or patch with a rolled
  edge and stitches, `letter` bends lettering round, `path` lays a cord. All of them find the surface
  by casting rays at it, given by `front`, `back`, `above`, `round_` or `globe`.
- Cloth gets a pale nap at its edges and glass shows only where it turns away: `EDGE_GLSL` in
  `src/render/surfaces.ts`.
- `node tests/cast.mjs [set ...]` photographs the cast close up.
- `tools/audio.py` renders every sound and song. Songs share one tempo and start together.

## Adding a room

A function in `rooms.py`, its height in `HEIGHTS`, its name in `ROOM_NAMES` and `WANDERERS`, and a
cell for it in `CELLS` (`src/sim/layout.ts`). `node tests/rules.mjs` checks that it can be walked
through; look at it with `node tests/shoot.mjs`.
