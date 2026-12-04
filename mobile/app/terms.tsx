import { LegalDocView } from '@/components';
import { terms } from '@/content/legal';
import { termsHi } from '@/content/legal.hi';

export default function Terms() {
  return <LegalDocView doc={terms} hindi={termsHi} />;
}
