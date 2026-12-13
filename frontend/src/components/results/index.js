/** How the result of each type of task is shown. Types without an entry show their headline. */

import StockReport from './StockReport.vue'

/** @type {Record<string, import('vue').Component>} */
export const resultViews = {
  'inv.stock_report': StockReport,
}
