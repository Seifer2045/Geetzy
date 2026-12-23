import { LegalWebView } from '@/components';
import { privacy } from '@/content/legal';
import { privacyHi } from '@/content/legal.hi';

// The public page brand.webUrl/privacy (admin/src/components/legal); the bundled text is the offline fallback.
export default function Privacy() {
  return <LegalWebView doc="privacy" fallback={privacy} fallbackHi={privacyHi} />;
}
