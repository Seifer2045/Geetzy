/** Credits for the Unsplash stand-in photos of a template preview (saved by the backend in templates.sample_photos). */
export type SampleCredit = { author: string; author_url: string };

export function sampleCredits(samplePhotos: unknown, used: number): SampleCredit[] {
  const photos = (samplePhotos as { photos?: unknown } | null)?.photos;
  if (!Array.isArray(photos)) return [];
  const seen = new Set<string>();
  const out: SampleCredit[] = [];
  for (const p of photos.slice(0, Math.max(1, used))) {
    const author = typeof p?.author === 'string' ? p.author : '';
    const url = typeof p?.author_url === 'string' && p.author_url.startsWith('https://unsplash.com/') ? p.author_url : '';
    if (author && url && !seen.has(url)) {
      seen.add(url);
      out.push({ author, author_url: url });
    }
  }
  return out;
}
