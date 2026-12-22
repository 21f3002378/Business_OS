/** Tasks in the owner's words. */

import { formatMoment } from "@/lib/format.js";

/** @typedef {import('@/api/tasks.js').Task} Task */

const STATES = {
  pending: { label: "Comes next", severity: "info" },
  ready: { label: "Starts soon", severity: "info" },
  running: { label: "Working", severity: "info" },
  waiting_children: { label: "With colleagues", severity: "info" },
  retry_scheduled: { label: "Waiting", severity: "secondary" },
  waiting: { label: "Waiting for it", severity: "secondary" },
  skipped: { label: "Not needed", severity: "secondary" },
  waiting_approval: { label: "Needs your approval", severity: "warn" },
  needs_help: { label: "Needs help", severity: "warn" },
  done: { label: "Done", severity: "success" },
  failed: { label: "Not done", severity: "danger" },
  cancelled: { label: "Cancelled", severity: "secondary" },
  waiting_credits: { label: "Waits for credits", severity: "warn" },
  given: { label: "New", severity: "info" },
  started: { label: "Started", severity: "info" },
  handed_in: { label: "Handed in", severity: "info" },
  sent_back: { label: "Sent back", severity: "warn" },
};

/**
 * @param {Pick<Task, 'status' | 'held_up'>} task
 * @returns {{ label: string, severity: string }} for a Tag
 */
export function taskState({ status, held_up: heldUp }) {
  if (heldUp) return STATES[heldUp.status];
  return STATES[status] ?? { label: status, severity: "secondary" };
}

/**
 * Who does a part of a run, in words: a post, a machine, another team, or what it waits for.
 * @param {{ kind?: string, member_id: string | null, wait_event?: string | null }} step
 * @param {(memberId: string | null) => string} nameOf
 */
export function partWho(step, nameOf) {
  if (step.kind === "wait")
    return `Waiting until ${step.wait_event ?? "something happens"}`;
  if (step.kind === "job") return "Machine";
  if (step.kind === "workflow") return "Another team";
  return nameOf(step.member_id);
}

/**
 * When a wait reminds or goes on by itself, or nothing.
 * @param {{ kind?: string, status: string, remind_on?: string | null, default_on?: string | null }} step
 */
export function waitDeadline(step) {
  if (step.kind !== "wait" || step.status !== "waiting") return null;
  if (step.default_on)
    return { label: "Goes on by itself", at: step.default_on };
  if (step.remind_on) return { label: "Reminds", at: step.remind_on };
  return null;
}

/**
 * Whether the employee is on it, so asking for the same thing again is pointless.
 * @param {Pick<Task, 'status'>} task
 */
export function isMoving({ status }) {
  return [
    "pending",
    "ready",
    "running",
    "waiting_children",
    "waiting",
    "retry_scheduled",
  ].includes(status);
}

/**
 * What happened, as one or two short sentences.
 * @param {Task} task
 * @param {string} who the employee's name
 * @param {string} [teller] who tells the owner about problems, when that is somebody else
 * @param {(memberId: string) => string} [nameOf] for the colleague a task waits for
 * @returns {string}
 */
export function taskSentence(
  task,
  who,
  teller = who,
  nameOf = () => "A colleague",
) {
  const reason = task.status_reason ? ` ${task.status_reason}` : "";
  // What the person wrote when they handed the work in, or what was to be done better
  const note = task.last_note?.text;
  switch (task.status) {
    case "given":
      return `${who} has this and has not started.`;
    case "started":
      return `${who} is working on it.`;
    case "handed_in":
      return note && task.last_note.step === "hand_in"
        ? `${who} handed it in: “${note}”. It waits for an Accept.`
        : `${who} handed it in. It waits for an Accept.`;
    case "sent_back":
      return note && task.last_note.step === "send_back"
        ? `Sent back to ${who}: “${note}”.`
        : `Sent back to ${who}.`;
    case "pending":
      return `${who} starts when the colleague before is done.`;
    case "ready":
      return `${who} is about to start.`;
    case "running":
      return `${who} is working on it now.`;
    case "retry_scheduled":
      return task.next_attempt_at
        ? `${who} continues ${formatMoment(task.next_attempt_at)}.${reason}`
        : `${who} continues soon.${reason}`;
    case "waiting_children":
      if (task.held_up) {
        const name = nameOf(task.held_up.member_id);
        return `${who} waits for ${name}. ${taskSentence(task.held_up, name)}`;
      }
      return `${who} gave this to colleagues and waits for their answers.${reason}`;
    case "waiting_approval":
      return `${who} is waiting for an answer.${reason}`;
    case "waiting_credits":
      return `${who} waits for credits. Ask for more, and this starts by itself.`;
    case "needs_help":
      return teller === who
        ? `${who} could not finish this.${reason}`
        : `${teller} says: ${who} could not finish this.${reason}`;
    case "done":
      if (task.last_note?.step === "hand_in")
        return `${who} finished this: “${note}”.`;
      return task.headline ?? `${who} finished this.`;
    case "cancelled":
      return `This was cancelled.${reason}`;
    default:
      return `This was not done.${reason}`;
  }
}

const SOON = 3_000;
const LATER = 30_000;

/**
 * How long to wait before asking the server again; null when nothing will change by itself.
 * @param {Pick<Task, 'status' | 'held_up'>[]} tasks
 * @returns {number | null} milliseconds
 */
export function pollDelay(tasks) {
  const moving = tasks.filter(isMoving);
  if (!moving.length) return null;
  // A task that waits for its next try may wait for minutes, or until tomorrow, and those
  // that wait for it as well
  const waits = (task) =>
    ["retry_scheduled", "pending"].includes(task.status) || task.held_up;
  return moving.every(waits) ? LATER : SOON;
}
