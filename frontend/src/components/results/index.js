/** How the result of each type of task is shown. Types without an entry show their headline. */

import FundsCheck from './FundsCheck.vue'
import PurchasePlan from './PurchasePlan.vue'
import StockReport from './StockReport.vue'

/** @type {Record<string, import('vue').Component>} */
export const resultViews = {
  'fin.funds_check': FundsCheck,
  'inv.restock_plan': PurchasePlan,
  'inv.stock_report': StockReport,
}
