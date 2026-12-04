import { create } from 'zustand';
import type { Language, Mood, MusicStyle, MyDate, Occasion, Relationship, Singer, SongDraft, SongSource, Trait } from '@/api/types';

/** Random id for one create flow (the server allows one personal song per id). */
export const newDraftId = () =>
  'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = Math.floor(Math.random() * 16);
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
  });

export type PickedPhoto = { uri: string; id: string };
/** Who the video is about: the user themselves ("For me") or someone else. null = not asked yet. */
export type ForWhom = 'me' | 'other';

/** First word of a name, max 20 letters (the name fields allow 20). */
export const firstName = (name: string | null | undefined) => (name ?? '').trim().split(/s+/)[0]?.slice(0, 20) ?? '';
export type PickedSong = { name: string; uri: string; durationSec: number };

type CreateFlowState = {
  occasion: Occasion;
  templateId: string | null;
  photos: PickedPhoto[];
  forWhom: ForWhom | null;
  /** "Someone else": their name, your name, a fun fact about them. */
  recipientName: string;
  senderName: string;
  funFact: string;
  /** "For me": your name and a fun fact about you (kept apart, so switching never loses what was typed). */
  selfName: string;
  selfFunFact: string;
  /** For me: remember the date in the profile. */
  saveMyDate: boolean;
  /** The date was filled from the profile (cleared again when switching to "Someone else"). */
  dateAutoFilled: boolean;
  /** The user's date for templates that show one (1–31 / 1–12): birthday, anniversary or special day. */
  birthDay: number | null;
  birthMonth: number | null;
  /** Only for templates whose video also shows the year. */
  birthYear: number | null;
  // song
  songSource: 'ai' | 'upload';
  mood: Mood;
  singer: Singer;
  language: Language;
  musicStyle: MusicStyle | null;
  relationship: Relationship | null;
  traits: Trait[];
  idea: string;
  /** The song made on the song screen (one per flow). */
  draftId: string;
  songDraft: SongDraft | null;
  version: number;
  retriesLeft: number;
  lyrics: string | null;
  upload: PickedSong | null;
  rightsConfirmed: boolean;
  trimStartSec: number;
  fade: boolean;
  giftId: string | null;

  set: (patch: Partial<Omit<CreateFlowState, 'set' | 'reset' | 'addPhotos' | 'removePhoto' | 'makeCover' | 'chooseFor' | 'songPayload'>>) => void;
  /** Picks "For me" / "Someone else" and fills what we already know (your name, your saved date). */
  chooseFor: (who: ForWhom, known: { userName: string; myDate?: MyDate | null }) => void;
  addPhotos: (photos: PickedPhoto[], max: number) => void;
  removePhoto: (id: string) => void;
  /** Moves a photo to the front (the first photo is the cover of the video). */
  makeCover: (id: string) => void;
  reset: () => void;
  /** `uploadPath` = where the own song was uploaded in Supabase Storage (mock: the local uri). */
  songPayload: (source: 'ai' | 'upload', uploadPath?: string) => SongSource;
};

const initial = {
  occasion: 'birthday' as Occasion,
  templateId: null,
  photos: [] as PickedPhoto[],
  forWhom: null as ForWhom | null,
  recipientName: '',
  senderName: '',
  funFact: '',
  selfName: '',
  selfFunFact: '',
  saveMyDate: true,
  dateAutoFilled: false,
  birthDay: null as number | null,
  birthMonth: null as number | null,
  birthYear: null as number | null,
  songSource: 'ai' as const,
  mood: 'happy' as Mood,
  singer: 'female' as Singer,
  language: 'hinglish' as Language,
  musicStyle: null as MusicStyle | null,
  relationship: null as Relationship | null,
  traits: [] as Trait[],
  idea: '',
  songDraft: null as SongDraft | null,
  version: 1,
  retriesLeft: 2,
  lyrics: null,
  upload: null,
  rightsConfirmed: false,
  trimStartSec: 0,
  fade: true,
  giftId: null,
};

export const useCreateFlow = create<CreateFlowState>()((set, get) => ({
  ...initial,
  draftId: newDraftId(),
  set: (patch) => set(patch),
  addPhotos: (photos, max) => set((s) => ({ photos: [...s.photos, ...photos].slice(0, max) })),
  removePhoto: (id) => set((s) => ({ photos: s.photos.filter((p) => p.id !== id) })),
  makeCover: (id) =>
    set((s) => {
      const photo = s.photos.find((p) => p.id === id);
      return photo ? { photos: [photo, ...s.photos.filter((p) => p.id !== id)] } : s;
    }),
  reset: () => set({ ...initial, draftId: newDraftId() }),
  chooseFor: (who, { userName, myDate }) =>
    set((s) => {
      const name = firstName(userName);
      if (who === 'me') {
        const fillDate = myDate && s.birthDay == null && s.birthMonth == null;
        return {
          forWhom: 'me',
          selfName: s.selfName || name,
          relationship: null, // "Who is X to you?" does not apply
          ...(fillDate ? { birthDay: myDate.day, birthMonth: myDate.month, birthYear: myDate.year, dateAutoFilled: true } : {}),
        };
      }
      return {
        forWhom: 'other',
        senderName: s.senderName || name,
        // your own saved date is not their date
        ...(s.dateAutoFilled ? { birthDay: null, birthMonth: null, birthYear: null, dateAutoFilled: false } : {}),
      };
    }),
  songPayload: (source, uploadPath) => {
    const s = get();
    if (source === 'upload' && s.upload) {
      return {
        type: 'upload',
        fileName: s.upload.name,
        storagePath: uploadPath ?? s.upload.uri,
        durationSec: s.upload.durationSec,
        trimStartSec: s.trimStartSec,
        fade: s.fade,
      };
    }
    return {
      type: 'ai',
      mood: s.mood,
      singer: s.singer,
      version: s.version,
      lyrics: s.lyrics ?? '',
      draftId: s.songDraft ? s.draftId : undefined,
      prefs: { language: s.language, musicStyle: s.musicStyle, relationship: s.relationship, traits: s.traits, idea: s.idea.trim() },
    };
  },
}));

/** The words the server gets, for either choice. */
export const giftWords = (s: Pick<CreateFlowState, 'forWhom' | 'recipientName' | 'senderName' | 'funFact' | 'selfName' | 'selfFunFact'>) => {
  const forSelf = s.forWhom === 'me';
  return {
    forSelf,
    recipientName: (forSelf ? s.selfName : s.recipientName).trim(),
    senderName: forSelf ? '' : s.senderName.trim(),
    funFact: (forSelf ? s.selfFunFact : s.funFact).trim(),
  };
};
