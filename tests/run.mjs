// Everything that must pass, side by side: node tests/run.mjs
import { spawn } from "node:child_process";

const started = performance.now();
const results = await Promise.all(
  ["rules", "play"].map(
    (name) =>
      new Promise((done) => {
        const child = spawn(process.execPath, [`tests/${name}.mjs`]);
        let out = "";
        child.stdout.on("data", (d) => (out += d));
        child.stderr.on("data", (d) => (out += d));
        child.on("exit", (code) => done({ name, code, out }));
      }),
  ),
);
for (const { name, code, out } of results)
  console.log(`--- ${name}: ${code ? "FAILED" : "passed"}\n${out.trim()}`);
console.log(`${((performance.now() - started) / 1000).toFixed(0)} s`);
process.exit(results.some((r) => r.code) ? 1 : 0);
