/**
 * Cuts a part of a decoded audio track and saves it as a WAV file, in the admin's browser (the backend on Vercel has no
 * ffmpeg). Used to keep a reference video's own sound as a template's song.
 */

const FADE_SEC = 0.03; // tiny fade at both ends so the cut does not click
const SILENT_RMS = 0.003; // about -50 dB: quieter than this = no real sound

const span = (buf: AudioBuffer, start: number, end: number) => {
  const from = Math.max(0, Math.floor(start * buf.sampleRate));
  const to = Math.min(buf.length, Math.ceil(end * buf.sampleRate));
  return { from, to: Math.max(from, to) };
};

/** True when `start`..`end` seconds have (almost) no sound. */
export function isSilent(buf: AudioBuffer, start: number, end: number): boolean {
  const { from, to } = span(buf, start, end);
  if (to - from <= 0) return true;
  let sum = 0;
  for (let ch = 0; ch < buf.numberOfChannels; ch++) {
    const data = buf.getChannelData(ch);
    for (let i = from; i < to; i++) sum += data[i] * data[i];
  }
  return Math.sqrt(sum / ((to - from) * buf.numberOfChannels)) < SILENT_RMS;
}

/** `start`..`end` seconds of the track as a 16-bit PCM WAV (same sample rate, max 2 channels). */
export function encodeWav(buf: AudioBuffer, start: number, end: number): Blob {
  const { from, to } = span(buf, start, end);
  const frames = to - from;
  const channels = Math.min(2, buf.numberOfChannels);
  const rate = buf.sampleRate;
  const bytes = frames * channels * 2;
  const out = new DataView(new ArrayBuffer(44 + bytes));

  const text = (at: number, s: string) => { for (let i = 0; i < s.length; i++) out.setUint8(at + i, s.charCodeAt(i)); };
  text(0, 'RIFF');
  out.setUint32(4, 36 + bytes, true);
  text(8, 'WAVE');
  text(12, 'fmt ');
  out.setUint32(16, 16, true); // fmt chunk size
  out.setUint16(20, 1, true); // PCM
  out.setUint16(22, channels, true);
  out.setUint32(24, rate, true);
  out.setUint32(28, rate * channels * 2, true); // bytes per second
  out.setUint16(32, channels * 2, true); // block align
  out.setUint16(34, 16, true); // bits per sample
  text(36, 'data');
  out.setUint32(40, bytes, true);

  const data = Array.from({ length: channels }, (_, ch) => buf.getChannelData(ch));
  const fade = Math.max(1, Math.round(FADE_SEC * rate));
  let at = 44;
  for (let i = 0; i < frames; i++) {
    const gain = Math.min(1, i / fade, (frames - 1 - i) / fade);
    for (let ch = 0; ch < channels; ch++) {
      const v = Math.max(-1, Math.min(1, data[ch][from + i] * gain));
      out.setInt16(at, v < 0 ? v * 0x8000 : v * 0x7fff, true);
      at += 2;
    }
  }
  return new Blob([out], { type: 'audio/wav' });
}
