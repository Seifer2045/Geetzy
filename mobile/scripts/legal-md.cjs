const ts = require(process.cwd() + '/node_modules/typescript');
const fs = require('fs'); const path = require('path');
// Writes docs/legal/TERMS.md + PRIVACY.md + REFUNDS.md + DELETE_ACCOUNT.md (and the Hindi *.hi.md) from src/content/legal.ts / legal.hi.ts,
// and admin/src/content/legal.json = the text of the public web pages /terms + /privacy + /refunds + /delete-account (the app shows those in a WebView).
// Run from mobile/: node scripts/legal-md.cjs
const os = require('os');
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'legal-md-')); const repo = path.resolve(process.cwd(), '..');
const tr = (f) => ts.transpileModule(fs.readFileSync(f, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText;
fs.writeFileSync(path.join(out, 'brand.js'), tr('src/config/brand.ts'));
fs.writeFileSync(path.join(out, 'legal.js'), tr('src/content/legal.ts').replace("'@/config/brand'", "'./brand.js'").replace('"@/config/brand"', '"./brand.js"'));
fs.writeFileSync(path.join(out, 'format.js'), tr('src/i18n/messages/format.ts'));
fs.writeFileSync(path.join(out, 'legal.hi.js'), tr('src/content/legal.hi.ts').replace(/['"]@\/config\/brand['"]/, "'./brand.js'").replace(/['"]@\/i18n\/messages\/format['"]/, "'./format.js'"));
const { terms, privacy, refunds, deleteAccount } = require(path.join(out, 'legal.js'));
const { termsHi, privacyHi, refundsHi, deleteAccountHi } = require(path.join(out, 'legal.hi.js'));
// The Hindi copy must keep the English structure (same section ids, block kinds, bullet counts, highlights).
const shape = (d) => JSON.stringify({
  h: (d.highlights || []).map((x) => x.icon),
  s: d.sections.map((x) => [x.id, x.blocks.map((b) => (typeof b === 'string' ? 's' : b.bullets.length))]),
});
for (const [name, en, hi] of [['terms', terms, termsHi], ['privacy', privacy, privacyHi], ['refunds', refunds, refundsHi], ['delete-account', deleteAccount, deleteAccountHi]]) {
  if (shape(en) !== shape(hi)) throw new Error(`legal.hi.ts "${name}" does not match legal.ts (ids / blocks / bullets / highlights)`);
}
const { brand } = require(path.join(out, 'brand.js'));
const md = (d, hi = false) => {
  const L = [`# ${brand.name} ${d.title}`, '', hi ? `_आख़िरी अपडेट: ${d.updated}_` : `_Last updated: ${d.updated}_`, '', d.intro, ''];
  if (d.highlights && d.highlights.length) {
    L.push(hi ? '### एक नज़र में' : '### At a glance', '');
    d.highlights.forEach((x) => L.push(`- **${x.title}:** ${x.text}`));
    L.push('');
  }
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
fs.writeFileSync(path.join(repo, 'docs/legal/REFUNDS.md'), md(refunds));
fs.writeFileSync(path.join(repo, 'docs/legal/REFUNDS.hi.md'), md(refundsHi, true));
fs.writeFileSync(path.join(repo, 'docs/legal/DELETE_ACCOUNT.md'), md(deleteAccount));
fs.writeFileSync(path.join(repo, 'docs/legal/DELETE_ACCOUNT.hi.md'), md(deleteAccountHi, true));
// The website (admin/ is deployed on its own, so it gets a copy, never an import).
const json = {
  brand: { name: brand.name, supportEmail: brand.supportEmail, owner: brand.legal.owner },
  en: { terms, privacy, refunds, 'delete-account': deleteAccount },
  hi: { terms: termsHi, privacy: privacyHi, refunds: refundsHi, 'delete-account': deleteAccountHi },
};
fs.mkdirSync(path.join(repo, 'admin/src/content'), { recursive: true });
fs.writeFileSync(path.join(repo, 'admin/src/content/legal.json'), `${JSON.stringify(json, null, 2)}\n`);
console.log('ok', terms.sections.length, privacy.sections.length, refunds.sections.length, deleteAccount.sections.length);
