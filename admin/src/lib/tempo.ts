/**
 * Song tempo (BPM) of a video, measured in the admin's browser: the backend runs on Vercel without ffmpeg, so it cannot read
 * audio. The browser decodes the file's audio track (Web Audio), we build an onset curve (how much louder each 10 ms gets)
 * and find the beat period by autocorrelation, preferring the usual 70–160 BPM range over its half / double.
 * Returns null when there is no audio or no clear beat. Good enough to tell the AI song roughly how fast to be.
 */

const HOP_SEC = 0.01;
const MIN_BPM = 60;
const MAX_BPM = 180;

export function estimateBpm(mono: Float32Array, sampleRate: number): { bpm: number; confidence: number } | null {
  const hop = Math.max(1, Math.round(sampleRate * HOP_SEC));
  const frames = Math.floor(mono.length / hop);
  if (frames < 400) return null; // under ~4 s: not enough beats to tell

  const energy = new Float32Array(frames);
  for (let f = 0; f < frames; f++) {
    let sum = 0;
    for (let i = f * hop, end = i + hop; i < end; i++) sum += mono[i] * mono[i];
    energy[f] = Math.log(1e-9 + sum / hop);
  }
  const onset = new Float32Array(frames);
  let mean = 0;
  for (let f = 1; f < frames; f++) {
    onset[f] = Math.max(0, energy[f] - energy[f - 1]);
    mean += onset[f];
  }
  mean /= frames;
  for (let f = 0; f < frames; f++) onset[f] -= mean;

  let zero = 0;
  for (let f = 0; f < frames; f++) zero += onset[f] * onset[f];
  if (zero <= 0) return null;

  const lagMin = Math.floor(60 / MAX_BPM / HOP_SEC);
  const lagMax = Math.ceil(60 / MIN_BPM / HOP_SEC);
  const acf = new Float32Array(lagMax + 2);
  for (let lag = lagMin - 1; lag <= lagMax + 1; lag++) {
    let s = 0;
    for (let f = lag; f < frames; f++) s += onset[f] * onset[f - lag];
    acf[lag] = s / (frames - lag);
  }
  let best = -1;
  let bestScore = -Infinity;
  for (let lag = lagMin; lag <= lagMax; lag++) {
    if (acf[lag] < acf[lag - 1] || acf[lag] < acf[lag + 1]) continue; // local peaks only
    const bpm = 60 / (lag * HOP_SEC);
    const prior = Math.exp(-0.5 * (Math.log2(bpm / 115) / 0.6) ** 2); // most songs sit around 90–140
    const score = acf[lag] * (0.6 + 0.4 * prior);
    if (score > bestScore) { bestScore = score; best = lag; }
  }
  if (best < 0) return null;
  // parabolic refinement of the peak
  const a = acf[best - 1], b = acf[best], c = acf[best + 1];
  const shift = a - 2 * b + c !== 0 ? (0.5 * (a - c)) / (a - 2 * b + c) : 0;
  const bpm = 60 / ((best + shift) * HOP_SEC);
  const confidence = acf[best] / (zero / frames);
  if (!Number.isFinite(bpm) || confidence < 0.05) return null;
  return { bpm: Math.round(bpm * 10) / 10, confidence: Math.round(confidence * 100) / 100 };
}

/**
 * Decodes the audio of a video file in the browser and measures its tempo. null = no audio, codec not supported, or no beat.
 * `start` / `end` (seconds) measure only the part the admin chose.
 */
export async function detectTempo(file: Blob, window_?: { start: number; end: number }): Promise<number | null> {
  const audio = await decodeMono(file);
  return audio ? tempoOf(audio, window_) : null;
}

export type MonoAudio = { mono: Float32Array; sampleRate: number };

/** The file's audio track as decoded by the browser (all channels). null = no audio / codec not supported. */
export async function decodeAudio(file: Blob): Promise<AudioBuffer | null> {
  const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctx) return null;
  const ctx = new Ctx();
  try {
    return await ctx.decodeAudioData(await file.arrayBuffer());
  } catch {
    return null;
  } finally {
    void ctx.close();
  }
}

/** All channels averaged into one track (for tempoOf). */
export function toMono(buffer: AudioBuffer): MonoAudio {
  const mono = new Float32Array(buffer.length);
  for (let ch = 0; ch < buffer.numberOfChannels; ch++) {
    const data = buffer.getChannelData(ch);
    for (let i = 0; i < data.length; i++) mono[i] += data[i] / buffer.numberOfChannels;
  }
  return { mono, sampleRate: buffer.sampleRate };
}

/** The file's audio as one mono track (decode once, then measure any part with tempoOf). null = no audio / not supported. */
export async function decodeMono(file: Blob): Promise<MonoAudio | null> {
  const buffer = await decodeAudio(file);
  return buffer ? toMono(buffer) : null;
}

/** Tempo of the whole track or of `start`..`end` seconds. */
export function tempoOf(audio: MonoAudio, window_?: { start: number; end: number }): number | null {
  const { mono, sampleRate } = audio;
  const from = window_ ? Math.max(0, Math.floor(window_.start * sampleRate)) : 0;
  const to = window_ ? Math.min(mono.length, Math.ceil(window_.end * sampleRate)) : mono.length;
  if (to - from <= 0) return null;
  return estimateBpm(mono.subarray(from, to), sampleRate)?.bpm ?? null;
}
