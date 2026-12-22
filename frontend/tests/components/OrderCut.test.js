import { flushPromises, mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as video from "@/api/video.js";
import OrderCut from "@/components/clients/OrderCut.vue";

vi.mock("@/api/video.js", async (original) => ({
  ...(await original()),
  getCut: vi.fn(),
  approveCut: vi.fn(),
  changeCut: vi.fn(),
  makeFinal: vi.fn(),
}));

const mountIt = () =>
  mount(OrderCut, {
    props: { companyId: "c1", orderId: "o1" },
    global: { plugins: [PrimeVue] },
  });

const cut = (more = {}) => ({
  id: "k1",
  round: 1,
  state: "planned",
  plan_text: "We keep four parts. We cut two mistakes.",
  change: null,
  sections: [{ title: "Welcome" }, { title: "Cooking" }],
  moments: [],
  clips: [],
  thumbnail: null,
  total: null,
  checks: [],
  titles: null,
  preview_file_id: null,
  final_file_id: null,
  downloads: [],
  may_make_final: false,
  final_pressed: false,
  ...more,
});

const button = (wrapper, text) =>
  wrapper.findAll("button").find((each) => each.text() === text);

describe("the cut of a video order (S39-09)", () => {
  beforeEach(() => vi.resetAllMocks());

  it("shows the plan and cuts nothing before Approve", async () => {
    video.getCut.mockResolvedValue({ cut: cut() });
    const wrapper = mountIt();
    await flushPromises();
    expect(wrapper.text()).toContain("We keep four parts.");
    expect(video.approveCut).not.toHaveBeenCalled();
    video.approveCut.mockResolvedValue({ cut: cut({ state: "approved" }) });
    await button(wrapper, "Approve the plan").trigger("click");
    await flushPromises();
    expect(video.approveCut).toHaveBeenCalledWith("c1", "o1");
    expect(wrapper.text()).toContain("The plan is approved");
  });

  it("sends one sentence of change, and that approves nothing", async () => {
    video.getCut.mockResolvedValue({ cut: cut() });
    video.changeCut.mockResolvedValue({
      cut: cut({ change: "Make it shorter." }),
    });
    const wrapper = mountIt();
    await flushPromises();
    await button(wrapper, "Change").trigger("click");
    await wrapper.find("textarea").setValue("Make it shorter.");
    await button(wrapper, "Plan again").trigger("click");
    await flushPromises();
    expect(video.changeCut).toHaveBeenCalledWith(
      "c1",
      "o1",
      "Make it shorter.",
    );
    expect(video.approveCut).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Ishaan is planning again");
    expect(
      button(wrapper, "Approve the plan").attributes("disabled"),
    ).toBeDefined();
  });

  it("shows the player, the sections, the checks, the downloads and the words", async () => {
    video.getCut.mockResolvedValue({
      cut: cut({
        state: "checked",
        preview_file_id: "f1",
        total: 125,
        sections: [
          { title: "Welcome", start: 0, end: 20 },
          { title: "Cooking", start: 20, end: 125 },
        ],
        checks: [
          { key: "length", ok: true, reason: "The length is right." },
          { key: "black", ok: false, reason: "There is a black piece." },
        ],
        downloads: [
          { key: "video", label: "The video" },
          { key: "srt", label: "Subtitles (SRT)" },
        ],
        titles: {
          title: "A simple dal",
          description: "Wash, then cook.",
          thumbnails: ["Easy dal"],
          chapters: [
            { title: "Welcome", start: 0 },
            { title: "Cooking", start: 20 },
          ],
        },
        may_make_final: true,
      }),
    });
    const wrapper = mountIt();
    await flushPromises();
    expect(wrapper.find("video").attributes("src")).toContain(
      "/files/f1/content",
    );
    expect(wrapper.text()).toContain("0:20 Cooking");
    expect(wrapper.text()).toContain("The length is right.");
    expect(wrapper.text()).toContain("Not fine");
    expect(wrapper.find('a[href$="/cut/download/srt"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("A simple dal");
    expect(wrapper.text()).toContain("0:20 Cooking");
    video.makeFinal.mockResolvedValue({
      cut: cut({ state: "checked", final_pressed: true }),
    });
    await button(wrapper, "Make the final file").trigger("click");
    await flushPromises();
    expect(video.makeFinal).toHaveBeenCalledWith("c1", "o1");
  });

  it("says nothing when the company has no video pack", async () => {
    video.getCut.mockRejectedValue(
      Object.assign(new Error("missing"), { status: 404 }),
    );
    const wrapper = mountIt();
    await flushPromises();
    expect(wrapper.text()).not.toContain("missing");
  });

  it("shows the moments of short clips as a card, then the shorts with their checks (S41-10)", async () => {
    video.getCut.mockResolvedValue({
      cut: cut({
        plan_text:
          "2 clips from your talk.\n1. Wash first (0:12 to 0:40, 28 s). Hook: Start here",
        moments: [
          {
            number: 1,
            title: "Wash first",
            hook: "Start here",
            start: 12,
            end: 40,
            seconds: 28,
            first_words: "First wash the lentils",
          },
        ],
      }),
    });
    const wrapper = mountIt();
    await flushPromises();
    expect(wrapper.text()).toContain("Riya's moments");
    expect(wrapper.text()).toContain("Wash first");
    expect(wrapper.text()).toContain("Hook: Start here");
    expect(wrapper.text()).not.toContain("Ishaan's plan");
    expect(button(wrapper, "Approve the plan")).toBeDefined();

    video.getCut.mockResolvedValue({
      cut: cut({
        state: "checked",
        preview_file_id: "f1",
        moments: [
          {
            number: 1,
            title: "Wash first",
            hook: "h",
            start: 1,
            end: 2,
            seconds: 28,
            first_words: "",
          },
        ],
        clips: [
          {
            number: 1,
            title: "Wash first",
            seconds: 28,
            state: "final",
            checks: [
              {
                key: "hook",
                ok: false,
                reason: "The clip does not start well.",
              },
            ],
            file_id: "f2",
          },
        ],
      }),
    });
    const again = mountIt();
    await flushPromises();
    expect(again.text()).toContain("The shorts");
    expect(again.text()).toContain("The clip does not start well.");
    expect(again.find("video").classes()).toContain("portrait");
    expect(
      again.findAll("a").some((a) => a.attributes("href")?.includes("f2")),
    ).toBe(true);
  });

  it('shows the thumbnail with its words and who picked it (S41-10)', async () => {
    video.getCut.mockResolvedValue({
      cut: cut({
        state: 'checked',
        preview_file_id: 'f1',
        thumbnail: {
          file_id: 'f9',
          text: 'Wash first',
          by_model: false,
          notes: [],
          checks: [],
        },
      }),
    })
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).toContain('The thumbnail')
    expect(wrapper.text()).toContain('Picked by code')
    expect(wrapper.find('img.thumb').attributes('src')).toContain('f9')
  })
});
