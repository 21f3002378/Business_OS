# Frontend

Vue 3 with PrimeVue. One page is one **view**; a view is built of **components**. Words for the
screen are in `i18n/` (English, and Hindi for the pages in `pages.hi.json`).

| Folder | What is in it |
| --- | --- |
| `views/` | One file per page (`HomeView`, `OfficeView`, `MoneyView`, `ThisCompanyView` ...). Routes are in `router.js` |
| `layouts/` | The frame around the pages (top bar, bottom bar, task drawer) |
| `components/` | Parts of a page, in a folder for the area that uses them (below) |
| `api/` | One file per part of the backend; each function is one request |
| `stores/` | Shared state (who is logged in, the company, the language) |
| `composables/` | Small reusable behaviour (polling, a live stream, the selected person) |
| `lib/` | Plain helpers with no screen: formats, labels, the office drawing, reading aloud |
| `i18n/` | Words of the screens, English and Hindi |

## Components by area

| Folder | What it holds |
| --- | --- |
| `common/` | Used in three areas or more: `LoadError`, `CopyText`, `SpeakButton`, `ListenButton`, `StatTile`, `SidePanel`, `MemberKindTag`, `WhatsAppButton` |
| `frame/` | The frame: top bar, bottom bar, account menu, icon, brand mark, sample banner |
| `home/` | The home page and the work drawer: tasks, approvals, the brief, key numbers |
| `results/` | How a finished job shows its result (funds check, payment reminders, purchase plan ...); `resultViewOf(type)` also finds the view of an own post's work |
| `office/` | The office and its people: employee panel, job card, org tree, trust levels, hiring |
| `people/` | People on the team, skill packs |
| `talk/`, `conversation/`, `writing/` | Talking with the CEO, the chat rooms, writing help |
| `clients/` | Enquiries, quotes, orders, deliveries, invoices |
| `money/` | Money by way, money that came in, open bills |
| `stock/` | Goods and stock movements, importing goods |
| `builder/` | Making a new company |
| `control/` | The "this company" page: agreements, my data, notices, rules, the order form; the workflow editor and the editors of the company's own lists (sprint 47); `control/own/` the form, test and desk box of your own post (S47-09) |
| `versions/` | The history of a version with **Go back** (`HistoryPanel`), used by the workflow, list, order form and own post pages (sprint 47) |
| `numbers/` | The Numbers page: Tara's answer card, its chart and its table (sprint 44) |
| `social/` | The Posts page of the social media team: the week's pack, the plan, the calendar, what Zoya may use, numbers from exports, settings (sprint 46) |

A component used by one area lives in that area's folder. When a second and third area use it,
it moves to `common/`.
