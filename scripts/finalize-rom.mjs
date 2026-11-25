// GB Studio hashes transient asset metadata into the four-byte save signature.
// This game keeps settings in RAM. Its v0.1 release keeps one stable save
// signature across clones. The global checksum covers those four bytes.
import { readFileSync, renameSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import path from "node:path";

const releaseSaveSignature = 0x87524018;
const [linkedRom, build, output] = process.argv.slice(2);
if (!linkedRom || !build || !output) {
  throw Error("Usage: node scripts/finalize-rom.mjs linked.gbc _gbsbuild output.gbc");
}
const rom = readFileSync(linkedRom);
const generated = readFileSync(path.join(build, "src/data/game_signature.c"), "utf8");
const signature = generated.match(/\bsave_signature\s*=\s*0x([\da-fA-F]{1,8})\s*;/);
const symbols = readFileSync(path.join(build, "build/rom/rat_bastards.noi"), "utf8");
const address = symbols.match(/^DEF _save_signature 0x([\da-fA-F]+)\s*$/m);
if (!signature || !address) {
  throw Error("Missing compiler-generated save signature or matching link symbol");
}
const offset = Number.parseInt(address[1], 16);
if (offset < 0x150 || offset + 4 > 0x4000 || rom.readUInt32LE(offset) !== Number.parseInt(signature[1], 16)) {
  throw Error("Linked ROM signature disagrees with its generated source and fixed-bank symbol");
}

function globalChecksum() {
  let sum = 0;
  for (let i = 0; i < rom.length; i++) {
    if (i !== 0x14e && i !== 0x14f) sum += rom[i];
  }
  return sum & 0xffff;
}
if (rom[0x143] !== 0xc0 || rom.readUInt16BE(0x14e) !== globalChecksum()) {
  throw Error("Expected a valid CGB-only compiler output");
}
rom.writeUInt32LE(releaseSaveSignature, offset);
rom.writeUInt16BE(globalChecksum(), 0x14e);
const staging = output + ".tmp-" + process.pid;
writeFileSync(staging, rom);
renameSync(staging, output);
console.log(createHash("sha256").update(rom).digest("hex"), output);
