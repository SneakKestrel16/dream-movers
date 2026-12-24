# Dream Movers

A co-op game in the browser for one to four removal men inside somebody else's nightmare. Mr. Pim
cannot sleep for bad memories: carry forty winks' worth of them out to the van before seven, with
tools that hold grudges, in a house that rearranges itself, past a Lodger who wants everything left
where it was. Whoever he catches comes back by parcel, wrong in some way.

**Play: <https://sneakkestrel16.github.io/dream-movers/>** (updated on every push to `main`)

Settings cover sound, captions, picture, mouse and keys, press-instead-of-hold, and comfort (shaking,
flicker, head bob, text size).

## Run it yourself

```bash
npm install
npm run dev
```

Open <http://localhost:5180>. One player opens a van and shares the code or link; the host's tab
runs the night, so it has to stay open. There is no server to run: `npm run build` makes `dist/`,
which any static web host can serve.

Add `?net=local` to play between tabs of one browser, and `&seed=N` to replay a house (the host's
console prints each night's seed).

## Check

| Command | What it does |
| --- | --- |
| `npm run check` | Formatting, lint and types |
| `npm test` | The rules, then the game itself in a hidden browser, side by side |
| `node tests/balance.mjs` | Bots play whole nights, to compare difficulty settings |
| `node tests/shoot.mjs`, `node tests/cast.mjs` | Photograph every room and model into `shots/` |

More in [docs](docs/README.md).
