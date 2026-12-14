/** Speaking and listening with what the browser has (decisions D80 and D81). */

import { ref, watch } from 'vue'

export const LANGUAGES = [
  { value: 'hi-IN', label: 'Hindi' },
  { value: 'en-IN', label: 'English' },
]

const LANGUAGE_KEY = 'businessos.speech.language'
const AGREED_KEY = 'businessos.speech.agreed'

/** @param {string} key */
function read(key) {
  try {
    return localStorage.getItem(key)
  } catch {
    return null // storage can be blocked by the browser
  }
}

/** @param {string} key @param {string} value */
function write(key, value) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // the choice then lasts until the page is loaded again
  }
}

/** The language the owner speaks, the same on every page. */
export const language = ref(read(LANGUAGE_KEY) === 'en-IN' ? 'en-IN' : 'hi-IN')
watch(language, (now) => write(LANGUAGE_KEY, now))

/** The owner has read where the sound goes. */
export const agreed = ref(read(AGREED_KEY) === 'yes')
watch(agreed, (now) => write(AGREED_KEY, now ? 'yes' : 'no'))

/** Who turns the sound into words. */
export const listener = () => (/\bEdg\//.test(navigator.userAgent) ? 'Microsoft' : 'Google')

/** @returns {(new () => any) | null} null in a browser that cannot listen */
export const recognizer = () => window.SpeechRecognition ?? window.webkitSpeechRecognition ?? null

const PROBLEMS = {
  'not-allowed': 'The browser may not use the microphone. Allow it next to the address, then try again.',
  'service-not-allowed': 'This browser does not allow listening. Please type instead.',
  'audio-capture': 'No microphone was found. Connect one, or type instead.',
  'no-speech': 'I heard nothing. Please try again, a little closer to the microphone.',
  network: 'Listening needs the internet, and it did not answer. Please try again, or type instead.',
  'language-not-supported': 'This browser cannot listen in this language. Try the other one.',
}

/** @param {string} code from the browser */
export const problemOf = (code) =>
  PROBLEMS[code] ?? 'Listening did not work. Please try again, or type instead.'

/**
 * The spoken words behind what is there already, with one space or line between.
 * @param {string} text @param {string} said @param {number} longest
 */
export function joined(text, said, longest) {
  const words = said.trim().replace(/\s+/g, ' ')
  if (!words) return text
  const gap = !text || /\s$/.test(text) ? '' : ' '
  return `${text}${gap}${words}`.slice(0, longest)
}

// --- Reading aloud ------------------------------------------------------------------------

/**
 * A voice for this language. Voices from the internet get the text, so they are only for
 * sample companies.
 * @param {string} lang @param {boolean} isSample
 * @returns {SpeechSynthesisVoice | null}
 */
export function voiceFor(lang, isSample) {
  const fitting = (window.speechSynthesis?.getVoices() ?? []).filter(
    (voice) =>
      voice.lang.replace('_', '-').toLowerCase() === lang.toLowerCase() &&
      (isSample || voice.localService),
  )
  // The voices from the internet sound much better
  return fitting.find((voice) => !voice.localService) ?? fitting[0] ?? null
}
