import { describe, expect, it } from "vitest";

import { formatMicros, formatMoment } from "@/lib/format.js";
import { pollDelay, taskSentence, taskState } from "@/lib/tasks.js";

import { makeTask } from "../helpers.js";

const STATUSES = [
  "pending",
  "ready",
  "running",
  "done",
  "waiting_children",
  "waiting_approval",
  "retry_scheduled",
  "needs_help",
  "failed",
  "cancelled",
];

describe("taskSentence", () => {
  it.each(STATUSES)("says %s in plain words", (status) => {
    const sentence = taskSentence(makeTask({ status, headline: null }), "Isha");

    expect(sentence).toMatch(/^(Isha|This) .*\.$/);
    expect(sentence).not.toContain("_");
    expect(taskState({ status }).label).not.toContain("_");
  });

  it("tells the result when there is one, and the reason when there is none", () => {
    expect(taskSentence(makeTask(), "Isha")).toBe("Soy wax lasts 6 days.");
    const stuck = makeTask({
      status: "needs_help",
      status_reason: "The AI service is busy.",
    });
    expect(taskSentence(stuck, "Isha")).toBe(
      "Isha could not finish this. The AI service is busy.",
    );
  });

  it("lets the CEO tell about the problem of an employee below", () => {
    const stuck = makeTask({
      status: "needs_help",
      status_reason: "The AI service is busy.",
    });

    expect(taskSentence(stuck, "Isha", "Aditi")).toBe(
      "Aditi says: Isha could not finish this. The AI service is busy.",
    );
    expect(taskSentence(makeTask(), "Isha", "Aditi")).toBe(
      "Soy wax lasts 6 days.",
    );
  });

  it("tells when a waiting task goes on", () => {
    const task = makeTask({
      status: "retry_scheduled",
      next_attempt_at: "2031-01-05T06:30:00Z",
    });

    expect(taskSentence(task, "Isha")).toMatch(
      /^Isha continues on 5 Jan at \d/,
    );
  });
});

describe("a task that waits for a colleague who is held up", () => {
  const held_up = {
    member_id: "isha",
    status: "retry_scheduled",
    status_reason: "The limit of 100 AI calls per day is reached.",
    next_attempt_at: "2031-01-05T06:30:00Z",
  };
  const task = makeTask({
    status: "waiting_children",
    headline: null,
    held_up,
  });

  it("says who, until when and why", () => {
    expect(taskSentence(task, "Aditi", "Aditi", () => "Isha")).toMatch(
      /^Aditi waits for Isha\. Isha continues on 5 Jan at .*m\. The limit of 100 AI calls per day/,
    );
    expect(taskState(task).label).toBe("Waiting");
  });

  it("is asked about rarely, with the parts that come after", () => {
    expect(
      pollDelay([task, { status: "retry_scheduled" }, { status: "pending" }]),
    ).toBe(30000);
    expect(pollDelay([task, { status: "running" }])).toBe(3000);
  });
});

describe("pollDelay", () => {
  it("asks often while somebody works, rarely while they wait, and else never", () => {
    const tasks = (...statuses) => statuses.map((status) => ({ status }));

    expect(pollDelay(tasks("done", "running"))).toBe(3000);
    expect(pollDelay(tasks("retry_scheduled", "ready"))).toBe(3000);
    expect(pollDelay(tasks("retry_scheduled", "done"))).toBe(30000);
    expect(
      pollDelay(tasks("done", "needs_help", "waiting_approval", "failed")),
    ).toBeNull();
    expect(pollDelay([])).toBeNull();
  });
});

describe("moments and small costs", () => {
  it("leaves out the day when it is today", () => {
    const now = new Date(2026, 11, 13, 18, 0);

    expect(formatMoment(new Date(2026, 11, 13, 9, 5).toISOString(), now)).toBe(
      "at 9:05 am",
    );
    expect(formatMoment(new Date(2026, 11, 14, 8, 0).toISOString(), now)).toBe(
      "on 14 Dec at 8:00 am",
    );
  });

  it("shows parts of a cent", () => {
    expect(formatMicros(9600)).toBe("$0.0096");
  });
});

describe("the work of a person", () => {
  const of = (status, lastNote = null) => ({ status, last_note: lastNote });
  const note = (text, step = "hand_in") => ({ step, text });

  it.each([
    [of("given"), "Ravi has this and has not started."],
    [of("started"), "Ravi is working on it."],
    [of("handed_in"), "Ravi handed it in. It waits for an Accept."],
    [
      of("handed_in", note("Packed 10 kg")),
      "Ravi handed it in: “Packed 10 kg”. It waits for an Accept.",
    ],
    [
      of("sent_back", note("Bigger", "send_back")),
      "Sent back to Ravi: “Bigger”.",
    ],
    [of("sent_back"), "Sent back to Ravi."],
    [of("done", note("Packed 10 kg")), "Ravi finished this: “Packed 10 kg”."],
  ])("%j", (task, sentence) => {
    expect(taskSentence(task, "Ravi")).toBe(sentence);
  });
});

describe("parts of a run (S36-07)", () => {
  const nameOf = () => "Neha";

  it("says who does each kind of part", async () => {
    const { partWho } = await import("@/lib/tasks.js");
    expect(partWho({ kind: "work", member_id: "m" }, nameOf)).toBe("Neha");
    expect(partWho({ kind: "job", member_id: null }, nameOf)).toBe("Machine");
    expect(partWho({ kind: "workflow", member_id: null }, nameOf)).toBe(
      "Another team",
    );
    expect(
      partWho(
        { kind: "wait", member_id: null, wait_event: "a client says yes" },
        nameOf,
      ),
    ).toBe("Waiting until a client says yes");
  });

  it("shows when a wait reminds or goes on by itself", async () => {
    const { waitDeadline, taskState, isMoving } = await import(
      "@/lib/tasks.js"
    );
    const wait = {
      kind: "wait",
      status: "waiting",
      remind_on: "2026-12-22T10:00:00Z",
      default_on: null,
    };
    expect(waitDeadline(wait).label).toBe("Reminds");
    expect(
      waitDeadline({ ...wait, default_on: "2026-12-23T10:00:00Z" }).label,
    ).toBe("Goes on by itself");
    expect(waitDeadline({ ...wait, status: "done" })).toBeNull();
    expect(taskState({ status: "waiting" }).label).toBe("Waiting for it");
    expect(taskState({ status: "skipped" }).label).toBe("Not needed");
    expect(isMoving({ status: "waiting" })).toBe(true);
  });
});
