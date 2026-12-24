# Gotchas

- **Rapier keeps applying a force until `resetForces`.** Pulls added up every step and threw the
  piano through the roof.
- **Rays find nothing until the world has stepped.** Moving a body is not enough. The client steps
  its world every frame though nothing in it falls, and a test that cast rays before the first step
  passed while the front door was blocked.
- **The kerb's round fence once crossed the front door.** Bots noticed, not pictures. The rules
  check now looks through every doorway.
- **Blender lamp colours are used as given.** Converting them from sRGB made every room neon.
- **Lettering smaller than about 20 cm bakes black**: too few texels. Give it a `glow` material.
- **Metaball helpers left in the scene block light** even if they are not exported. Remove the object.
- **Backwards-wound sheets bake black.** Pass `flip=True` to `Kit.surface`.
- **AAC pads sound files**, so loops carry 0.2 s of themselves at both ends and play between.
- **Node runs the `.ts` files directly** but refuses parameter properties and enums.
- **postprocessing 6.39 wants three.js below 0.188**, hence the pinned version.
- **The test browser's own mouse moves turn the player's head.** Move the mouse before aiming.
- **GitHub Pages answers the odd request with 503.** `fetch` does not count that as a failure, and one
  such answer kept the whole game on its loading screen. Load files through `src/fetch.ts`, which
  tries again; `node tests/play.mjs patchy` refuses every file once.
- **Glass blackens what is inside it.** It cast shadows and counted in the baked contact shade. Keep it
  on a joint of its own with only `plain_glass` materials; `shade_ao` and `Lit` leave those out.
- **Small rings cost as much as big ones** if they have a fixed number of faces: a watch chain once
  outweighed the coat it hung on. `Bench.ring` sizes its detail.
- **The packer only thins `cast.glb`.** Rooms must keep every face, because their light is painted on.
- **A click taken as a key binding still clicks.** The press, release, click and menu all have to be
  swallowed, but only those of the same press, or the next real click is lost.
