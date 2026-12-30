import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { ApiError } from '@/api/http';
import { openPaywall } from '@/billing/paywall';
import { showAlert } from '@/components/AppAlert';
import { queryKeys, useBilling, useCreateGift } from '@/api/hooks';
import type { SongMode, Template } from '@/api/types';
import { uploadGiftFiles } from '@/api/upload';
import { getT } from '@/i18n';
import { giftWords, newDraftId, useCreateFlow } from '@/store/createFlow';

/**
 * Which song the gift sends. 'none' = no song in the request: a silent video, or a 'fixed' template using its own song.
 * A 'fixed' template only takes the user's song when they chose "My song" and picked a file.
 */
export const songKindFor = (mode: SongMode | undefined, source: 'ai' | 'upload', hasUpload: boolean): 'none' | 'ai' | 'upload' => {
  if (mode === 'none') return 'none';
  if (mode === 'upload') return 'upload';
  if (mode === 'fixed') return source === 'upload' && hasUpload ? 'upload' : 'none';
  return 'ai';
};

/** Uploads the photos (and own song), sends the draft to the API and opens the Making screen. */
export const useStartGift = () => {
  const mutation = useCreateGift();
  const queryClient = useQueryClient();
  const billing = useBilling().data;
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const start = async () => {
    const s = useCreateFlow.getState();
    if (!s.templateId) {
      showAlert(getT().errors.pickTemplate, undefined, undefined, { tone: 'warning' });
      return;
    }
    // Not enough credits: say so before uploading anything. The server checks again and has the last word.
    if (billing && !billing.canMakeVideo) {
      openPaywall();
      return;
    }
    try {
      setUploading(true);
      setUploadProgress(0);
      // Silent videos have no song at all. The template is already cached by the details screen.
      const tpl = queryClient.getQueryData<Template>(queryKeys.template(s.templateId));
      const dated = !!tpl?.needsBirthday;
      // What the gift's music is: nothing (silent / the template's own song), the user's upload, or their AI song.
      const songKind = songKindFor(tpl?.songMode, s.songSource, !!s.upload);
      const ownSong = songKind === 'upload' && s.upload ? { uri: s.upload.uri, name: s.upload.name } : null;
      const files = await uploadGiftFiles(
        s.photos.map((p) => p.uri),
        ownSong,
        (done, total) => setUploadProgress(done / total),
      );
      setUploading(false);

      const words = giftWords(s);
      const gift = await mutation.mutateAsync({
        templateId: s.templateId,
        ...words,
        saveMyDate: words.forSelf && dated && s.saveMyDate,
        birthDay: dated ? s.birthDay : null,
        birthMonth: dated ? s.birthMonth : null,
        birthYear: dated && tpl?.needsYear ? s.birthYear : null,
        photoPaths: files.photoPaths,
        song: songKind === 'none' ? null : s.songPayload(songKind, files.songPath),
        requestId: s.draftId,
      });
      // The song now belongs to this gift; the next gift gets a new draft id (and its own song).
      s.set({ giftId: gift.id, songDraft: null, draftId: newDraftId() });
      router.push({ pathname: '/create/making', params: { giftId: gift.id } });
    } catch (e) {
      if (e instanceof ApiError && e.code === 'insufficient_credits') {
        openPaywall();
        return;
      }
      showAlert(getT().errors.couldNotStart, e instanceof Error ? e.message : getT().common.pleaseTryAgain, undefined, { tone: 'error' });
    } finally {
      setUploading(false);
    }
  };

  return { start, isPending: uploading || mutation.isPending, uploading, uploadProgress };
};
