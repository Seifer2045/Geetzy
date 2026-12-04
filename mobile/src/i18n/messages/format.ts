// Dates, times and small formatted words (utils/format.ts, BirthdayPicker).
const en = {
  months: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
  monthsShort: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
  goodMorning: 'Good morning',
  goodAfternoon: 'Good afternoon',
  goodEvening: 'Good evening',
  now: 'Now',
  minutesShort: (n: number) => `${n}m`,
  hoursShort: (n: number) => `${n}h`,
  yesterday: 'Yesterday',
  daysShort: (n: number) => `${n}d`,
  seconds: (n: string) => `${n}s`,
};

const hi: typeof en = {
  months: ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर'],
  monthsShort: ['जन॰', 'फ़र॰', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुला॰', 'अग॰', 'सित॰', 'अक्टू॰', 'नव॰', 'दिस॰'],
  goodMorning: 'सुप्रभात',
  goodAfternoon: 'नमस्ते',
  goodEvening: 'शुभ संध्या',
  now: 'अभी',
  minutesShort: (n) => `${n} मिनट`,
  hoursShort: (n) => `${n} घंटे`,
  yesterday: 'कल',
  daysShort: (n) => `${n} दिन`,
  seconds: (n) => `${n} सेकंड`,
};

export default { en, hi };
