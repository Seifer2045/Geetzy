/**
 * Phone sign-in works for ONE test account until there is a real SMS provider. The server checks the number and code
 * too (backend/app/api/phone_login.py, TEST_PHONE / TEST_PHONE_OTP): change both places together.
 */
export const TEST_PHONE = '9999999955';
/** Mock mode only (no server): the code the fake sign-in accepts. Real mode: the server checks it. */
export const MOCK_OTP = '123456';

/** `phone` = the 10 digits after +91. Any other number is declined before a code is asked for. */
export const isTestPhone = (phone: string) => phone === TEST_PHONE;
