/** A WhatsApp link with the text filled in. The app sends nothing: the owner presses Send there. */

/**
 * Only digits; a leading 0 goes away; ten digits get 91 (India). Anything else is not clear.
 * @param {string | null | undefined} phone
 * @returns {string | null}
 */
export function whatsappNumber(phone) {
  const digits = String(phone ?? '').replace(/\D/g, '')
  if (!digits) return null
  const plain = digits.replace(/^0+/, '')
  if (plain.length === 10) return `91${plain}`
  // With a country code already: 91 and ten digits, or another country's 11 to 15 digits
  if (/^91\d{10}$/.test(plain) || (!digits.startsWith('0') && plain.length >= 11 && plain.length <= 15))
    return plain
  return null
}

/**
 * @param {string | null | undefined} phone
 * @param {string} text
 * @returns {string | null} null when the number is not clear
 */
export function whatsappLink(phone, text) {
  const number = whatsappNumber(phone)
  return number ? `https://wa.me/${number}?text=${encodeURIComponent(text)}` : null
}
