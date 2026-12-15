/** Words for work that people were given. */

export const WORK_STATES = {
  given: 'New',
  started: 'Started',
  handed_in: 'Handed in',
  sent_back: 'Sent back',
  done: 'Done',
  cancelled: 'Taken back',
}

/** The buttons, in the order they are shown, and whether a note is needed. */
export const WORK_STEPS = {
  start: { label: 'Start', note: 'none' },
  hand_in: { label: 'Hand in', note: 'optional' },
  accept: { label: 'Accept', note: 'none' },
  send_back: { label: 'Send back', note: 'needed' },
  take_back: { label: 'Take back', note: 'none' },
}

/**
 * The steps this person may take, as buttons, without "take back" for work that is still
 * with the person (the owner has that on the people page).
 * @param {string[]} may
 */
export function buttonsFor(may) {
  return Object.keys(WORK_STEPS)
    .filter((step) => may.includes(step))
    .map((step) => ({ step, ...WORK_STEPS[step] }))
}
