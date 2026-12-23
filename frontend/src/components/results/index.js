/** How the result of each type of task is shown. Types without an entry show their headline. */

import FundsCheck from './FundsCheck.vue'
import HireAnswer from './HireAnswer.vue'
import ManagementWeek from './ManagementWeek.vue'
import MoneyReport from './MoneyReport.vue'
import MorningBrief from './MorningBrief.vue'
import OwnResult from './OwnResult.vue'
import PaymentReminders from './PaymentReminders.vue'
import PriceCheck from './PriceCheck.vue'
import PurchasePlan from './PurchasePlan.vue'
import StockReport from './StockReport.vue'

/** @type {Record<string, import('vue').Component>} */
export const resultViews = {
  'fin.funds_check': FundsCheck,
  'an.price_check': PriceCheck,
  'an.weekly_numbers': MoneyReport,
  'fin.money_report': MoneyReport,
  'fin.payment_reminders': PaymentReminders,
  'inv.restock_plan': PurchasePlan,
  'inv.stock_report': StockReport,
  'org.hire': HireAnswer,
  'org.manage': ManagementWeek,
  'org.morning_brief': MorningBrief,
}

/** The work of an owner's own post: "ab.sort.own_1_1" (S47-09). */
const OWN_WORK = /^ab\.[a-z_]+\.own_\d+_\d+$/

/**
 * How a task of this type shows its result; null: its headline.
 * @param {string} type
 * @returns {import('vue').Component | null}
 */
export const resultViewOf = (type) => resultViews[type] ?? (OWN_WORK.test(type) ? OwnResult : null)
