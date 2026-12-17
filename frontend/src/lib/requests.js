/** What an answer means for each kind of request, in the owner's words. */

/**
 * @typedef {object} RequestWords
 * @property {string} approve the button
 * @property {string} reject the button
 * @property {string} rejectIt the button that confirms the "no"
 * @property {string} nothing what happened when the owner did not say yes
 * @property {string | null} example of a change that works; null when only yes and no make sense
 * @property {string} after what happens after a yes
 */

/**
 * @param {Record<string, any>} card
 * @returns {RequestWords}
 */
export function requestWords(card) {
  if (card.list_proposal) {
    return {
      approve: card.list_proposal.is_change ? 'Change the list' : 'Make this list',
      reject: 'No',
      rejectIt: 'Reject it',
      nothing: 'The list stays as it was.',
      example: 'add the city',
      after: 'If you approve, the list is under Lists and you fill in the lines yourself.',
    }
  }
  if (card.work) {
    return {
      approve: `Hire ${card.name}`,
      reject: 'No',
      rejectIt: 'Hire nobody',
      nothing: 'Nobody was hired.',
      example: 'only on Mondays',
      after:
        `${card.name} starts on probation and does the first work today. On probation, ` +
        `${card.name} asks you before every change. You can let ${card.name} go at any time.`,
    }
  }
  if (card.reminders) {
    return {
      approve: 'Approve',
      reject: 'Reject',
      rejectIt: 'Reject it',
      nothing: 'No reminder was noted.',
      example: 'make the texts shorter',
      after:
        'BusinessOS sends nothing: you copy the texts and send them yourself. If you approve, it ' +
        'notes that these customers were reminded today, so nobody reminds them twice.',
    }
  }
  if (card.quote) {
    return {
      approve: 'Approve',
      reject: 'Reject',
      rejectIt: 'Reject it',
      nothing: 'There is no quote.',
      example: '10 percent less',
      after:
        'BusinessOS sends nothing: if you approve, you copy the letter and send it yourself. When ' +
        'the client answers, say so on the page Clients.',
    }
  }
  if (card.invoice) {
    return {
      approve: 'Approve',
      reject: 'Reject',
      rejectIt: 'Reject it',
      nothing: 'There is no invoice.',
      // The amount stands in the quote that the client accepted
      example: null,
      after:
        'If you approve, the invoice gets its number and BusinessOS writes down that the client ' +
        'owes you this. It sends nothing: you copy the text and send it yourself.',
    }
  }
  return {
    approve: 'Approve',
    reject: 'Reject',
    rejectIt: 'Reject it',
    nothing: 'Nothing was ordered.',
    example: `half the ${card.orders?.[0]?.lines[0]?.name ?? 'first item'}`,
    after:
      'If you approve, BusinessOS writes down these orders and the money you promise. It sends ' +
      'nothing: you still place the orders with the suppliers yourself.',
  }
}
