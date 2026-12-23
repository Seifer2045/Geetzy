// Share-target tiles for S8, from the app's own marks (mobile/src/components/SocialGlyph.tsx, Tabler brand icons, MIT).
// node icons.cjs  ->  assets/icons/whatsapp.png, instagram.png (396 px)
const path = require('path');
const sharp = require(path.resolve(__dirname, '../../../admin/node_modules/sharp'));
const OUT = path.resolve(__dirname, '../assets/icons');
const S = 396;
const glyph = {
  whatsapp: `<path d="M3 21l1.65-3.8a9 9 0 1 1 3.4 2.9L3 21"/><path d="M9 10a.5.5 0 0 0 1 0V9a.5.5 0 0 0-1 0v1a5 5 0 0 0 5 5h1a.5.5 0 0 0 0-1h-1a.5.5 0 0 0 0 1"/>`,
  instagram: `<rect x="4" y="4" width="16" height="16" rx="4.5"/><circle cx="12" cy="12" r="3.6"/><path d="M16.6 7.4v.01" stroke-width="2.6"/>`,
};
const tile = {
  whatsapp: `<circle cx="12" cy="12" r="12" fill="#25D366"/>`,
  instagram: `<defs><radialGradient id="g" cx="0.3" cy="1.07" r="1.25">
      <stop offset="0" stop-color="#FEDA75"/><stop offset="0.12" stop-color="#FEDA75"/><stop offset="0.33" stop-color="#FA7E1E"/>
      <stop offset="0.55" stop-color="#D62976"/><stop offset="0.78" stop-color="#962FBF"/><stop offset="1" stop-color="#4F5BD5"/></radialGradient></defs>
    <rect width="24" height="24" rx="6.6" fill="url(#g)"/>`,
};
(async () => {
  for (const k of Object.keys(glyph)) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${S}" height="${S}" viewBox="0 0 24 24">${tile[k]}
      <g transform="translate(12 12) scale(0.62) translate(-12 -12)" fill="none" stroke="#fff" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">${glyph[k]}</g></svg>`;
    await sharp(Buffer.from(svg)).png().toFile(path.join(OUT, `${k}.png`));
    console.log(k);
  }
})();
