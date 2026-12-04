const ts = require(process.cwd() + '/node_modules/typescript');
const fs = require('fs'); const path = require('path');
// Writes docs/legal/TERMS.md + PRIVACY.md (and the Hindi TERMS.hi.md + PRIVACY.hi.md) from src/content/legal.ts / legal.hi.ts.
// Run from mobile/: node scripts/legal-md.cjs
const os = require('os');
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'legal-md-')); const repo = path.resolve(process.cwd(), '..');
const tr = (f) => ts.transpileModule(fs.readFileSync(f, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText;
fs.writeFileSync(path.join(out, 'brand.js'), tr('src/config/brand.ts'));
fs.writeFileSync(path.join(out, 'legal.js'), tr('src/content/legal.ts').replace("'@/config/brand'", "'./brand.js'").replace('"@/config/brand"', '"./brand.js"'));
fs.writeFileSync(path.join(out, 'format.js'), tr('src/i18n/messages/format.ts'));
fs.writeFileSync(path.join(out, 'legal.hi.js'), tr('src/content/legal.hi.ts').replace(/['"]@\/config\/brand['"]/, "'./brand.js'").replace(/['"]@\/i18n\/messages\/format['"]/, "'./format.js'"));
const { terms, privacy } = require(path.join(out, 'legal.js'));
const { termsHi, privacyHi } = require(path.join(out, 'legal.hi.js'));
const { brand } = require(path.join(out, 'brand.js'));
const md = (d, hi = false) => {
  const L = [`# ${brand.name} ${d.title}`, '', hi ? `_आख़िरी अपडेट: ${d.updated}_` : `_Last updated: ${d.updated}_`, '', d.intro, ''];
  d.sections.forEach((s, i) => {
    L.push(`## ${i + 1}. ${s.heading}`, '');
    s.blocks.forEach((b) => {
      if (typeof b === 'string') L.push(b, '');
      else { b.bullets.forEach((x) => L.push(typeof x === 'string' ? `- ${x}` : `- **${x.term}:** ${x.text}`)); L.push(''); }
    });
  });
  const src = hi ? 'legal.hi.ts' : 'legal.ts';
  L.push('---', '', `_Generated from \`mobile/src/content/${src}\`. Edit that file, then run \`node scripts/legal-md.cjs\` from \`mobile/\`._`, '');
  return L.join('\n');
};
fs.mkdirSync(path.join(repo, 'docs/legal'), { recursive: true });
fs.writeFileSync(path.join(repo, 'docs/legal/TERMS.md'), md(terms));
fs.writeFileSync(path.join(repo, 'docs/legal/PRIVACY.md'), md(privacy));
fs.writeFileSync(path.join(repo, 'docs/legal/TERMS.hi.md'), md(termsHi, true));
fs.writeFileSync(path.join(repo, 'docs/legal/PRIVACY.hi.md'), md(privacyHi, true));
console.log('ok', terms.sections.length, privacy.sections.length, termsHi.sections.length, privacyHi.sections.length);
