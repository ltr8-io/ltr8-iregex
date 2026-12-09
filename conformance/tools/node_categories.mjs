// Writes the General_Category that node's own Unicode data gives each code point, null for a
// surrogate.
// usage: node node_categories.mjs OUT.json
import { writeFileSync } from 'node:fs';

const CATS29 = ['Lu', 'Ll', 'Lt', 'Lm', 'Lo', 'Mn', 'Mc', 'Me', 'Nd', 'Nl', 'No', 'Pc', 'Pd', 'Ps',
  'Pe', 'Pi', 'Pf', 'Po', 'Zs', 'Zl', 'Zp', 'Sm', 'Sc', 'Sk', 'So', 'Cc', 'Cf', 'Cn', 'Co'];
const cats = new Array(0x110000).fill(null);
let all = '';
for (let cp = 0; cp <= 0x10ffff; cp++) {
  if (cp < 0xd800 || cp > 0xdfff) all += String.fromCodePoint(cp);
}
// One pass of each category's escape over every scalar value, rather than 29 tests a code point.
for (const cat of CATS29) {
  for (const m of all.matchAll(new RegExp(`\\p{gc=${cat}}`, 'gu'))) {
    const cp = m[0].codePointAt(0);
    if (cats[cp] !== null) throw new Error(`U+${cp.toString(16)} is in ${cats[cp]} and ${cat}`);
    cats[cp] = cat;
  }
}
for (let cp = 0; cp <= 0x10ffff; cp++) {
  if ((cp < 0xd800 || cp > 0xdfff) && cats[cp] === null) throw new Error(`U+${cp.toString(16)}`);
}
writeFileSync(process.argv[2], JSON.stringify(cats));
console.error(`node ${process.version} (unicode ${process.versions.unicode})`);
