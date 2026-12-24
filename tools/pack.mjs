// Shrinks models for the web, in place: node tools/pack.mjs file.glb ...
// Positions stay plain numbers in metres, only rounded, because the game's shaders and joints read
// them; the rest is packed small, then all of it goes through meshopt.
import { readFileSync } from "node:fs";
import { Logger, NodeIO } from "@gltf-transform/core";
import { EXTMeshoptCompression, KHRMeshQuantization } from "@gltf-transform/extensions";
import { dedup, prune, quantize, reorder, simplify, weld } from "@gltf-transform/functions";
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from "meshoptimizer";

const surfaces = JSON.parse(readFileSync(new URL("../src/render/surfaces.json", import.meta.url), "utf8"));
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO()
  .registerExtensions([EXTMeshoptCompression, KHRMeshQuantization])
  .registerDependencies({ "meshopt.decoder": MeshoptDecoder, "meshopt.encoder": MeshoptEncoder });

const round = (accessor, steps) => {
  const list = accessor?.getArray();
  if (!(list instanceof Float32Array)) return;
  for (let i = 0; i < list.length; i++) list[i] = Math.round(list[i] * steps) / steps;
};

await Promise.all(
  process.argv.slice(2).map(async (path) => {
    const doc = await io.read(path);
    if (doc.getRoot().listExtensionsUsed().some((e) => e.extensionName === "EXT_meshopt_compression")) return;
    doc.setLogger(new Logger(Logger.Verbosity.ERROR));
    for (const mesh of doc.getRoot().listMeshes())
      for (const part of mesh.listPrimitives()) {
        round(part.getAttribute("POSITION"), 8192);
        round(part.getAttribute("TEXCOORD_0"), 2048);
      }
    // Only patterned surfaces read these, and without them neighbours can share corners.
    if (path.endsWith("cast.glb"))
      for (const mesh of doc.getRoot().listMeshes())
        for (const part of mesh.listPrimitives())
          if (!(part.getMaterial()?.getName().split("_")[0] in surfaces)) part.setAttribute("TEXCOORD_0", null);
    await doc.transform(
      dedup(),
      weld(),
      // Puppets are built from more faces than they need; rooms may not change, their light is painted on.
      ...(path.endsWith("cast.glb") ? [simplify({ simplifier: MeshoptSimplifier, ratio: 0.3, error: 0.004 })] : []),
      quantize({ pattern: /^(NORMAL|TEXCOORD_1|COLOR_\d)$/, quantizeNormal: 10, quantizeTexcoord: 16, quantizeColor: 8 }),
      reorder({ encoder: MeshoptEncoder }),
      prune({ keepAttributes: true, keepLeaves: true }),
    );
    doc
      .createExtension(EXTMeshoptCompression)
      .setRequired(true)
      .setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
    await io.write(path, doc);
  }),
);
