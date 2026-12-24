// The game's own data and physics, for checks that run without a browser.
import { readFileSync } from "node:fs";
import RAPIER from "@dimforge/rapier3d-compat";

const read = (path) => JSON.parse(readFileSync(new URL(`../public/assets/${path}`, import.meta.url), "utf8"));
await RAPIER.init();
export const R = RAPIER;
export const rooms = Object.fromEntries(
  ["sleeper", "kitchen", "classroom", "bathroom", "stage", "dentist", "kerb"].map((n) => [
    n,
    read(`rooms/${n}.json`),
  ]),
);
export const things = read("models/cast.json");
