import { LegalDocView } from '@/components';
import { privacy } from '@/content/legal';
import { privacyHi } from '@/content/legal.hi';

export default function Privacy() {
  return <LegalDocView doc={privacy} hindi={privacyHi} />;
}
