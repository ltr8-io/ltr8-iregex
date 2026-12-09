// Keeps the candidates whose category node's own Unicode data confirms.
// usage: node stable_categories.mjs CANDIDATES.json OUT.json
import { readFileSync, writeFileSync } from 'node:fs';

const [candidatesPath, outPath] = process.argv.slice(2);
const candidates = JSON.parse(readFileSync(candidatesPath, 'utf8'));
const kept = candidates
  .filter(([cp, cat]) => new RegExp(`^\\p{gc=${cat}}$`, 'u').test(String.fromCodePoint(cp)))
  .map(([cp]) => cp);
writeFileSync(outPath, JSON.stringify(kept));
console.error(`node (Unicode ${process.versions.unicode}) agrees on ${kept.length} of ${candidates.length}`);
