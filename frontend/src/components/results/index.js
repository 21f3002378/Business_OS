/** How the result of each type of task is shown. Types without an entry show their headline. */

import FundsCheck from './FundsCheck.vue'
import HireAnswer from './HireAnswer.vue'
import ManagementWeek from './ManagementWeek.vue'
import MoneyReport from './MoneyReport.vue'
import MorningBrief from './MorningBrief.vue'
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
