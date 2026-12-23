# The engine

One engine for many teams ("the universal agent"). It holds no business of its own: what a
company does is in `backend/catalog/` (data), and the engine only reads it and runs it. The
rules: an AI reads, chooses from lists and writes sentences; code calculates and decides.

| Part | What it does |
| --- | --- |
| `dispatcher.py` | Reads events and schedules, and starts the work that waits for them |
| `tick.py`, `running.py` | The clock: one pass of the dispatcher and the tasks that are due; a note that it is alive |
| `agent.py` | The agent loop: one job, its abilities and settings, one model call at a time |
| `gate.py` | The permission gate: what a post may touch, and what needs the owner's yes |
| `steps.py` | The record of steps: what was read, chosen, written |
| `data_rule.py`, `model_list.py` | What the model may see of a company, and the list of models it may be asked |
| `execution.py`, `delegation.py` | Doing a task, and handing it to another post |
| `workflows.py` | The workflow runner: steps of work from the catalog, copied into a company. A run reads the body of its own version to the end (`run_doc`, sprint 47); `settings_of` reads what an owner may change from the file's `may_change` |
| `recipes.py` | The ready recipes that start a job |
| `abilities/` | What a post can do: read, check, fill a form, sort, write, plan steps. `lists.py` reads a company's own step lists, checklists and text plans through a reader the company service registers at start (`set_company_lists`; `plan_for`, `checklist_for`, `steps_for`: the company's version, else the file), as the engine imports no service |
| `tools/analysis/` | Datasets that code reads and functions that code runs for the Analyst's questions (pandas lives only here) |
| `tools/` | The registry of tools and the receivers that write into the company |
| `packs.py` | The contract of a pack (a kind of business adds its own receivers and pages) |
| `gateway/` | The only door to a model: routes, limits, adapters (Claude, Gemini, LM Studio, a stand-in) |
| `catalog/` | The helper that finds the catalog folders, the job file and the workflow file; `workflow_files.check_workflow(doc)` checks one workflow (a file, or a company's own version) |

Only `gateway/`, the agent loop and its helpers, and the command line may import the gateway
(a test checks it). A model is never called inside a web request.
