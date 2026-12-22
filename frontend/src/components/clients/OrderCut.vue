<script setup>
import Button from "primevue/button";
import Message from "primevue/message";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import {
  approveCut,
  changeCut,
  chooseVoice,
  cutDownloadUrl,
  editScriptLine,
  getCut,
  makeFinal,
  nameSpeakers,
} from "@/api/video.js";
import { contentUrl } from "@/api/media.js";
import TalkBlock from "@/components/clients/TalkBlock.vue";
import ToldBlock from "@/components/clients/ToldBlock.vue";
import CopyText from "@/components/common/CopyText.vue";

/** The cut of a video order: Ishaan's plan, the made video with its checks, the words for it. */

const props = defineProps({
  companyId: { type: String, required: true },
  orderId: { type: String, required: true },
});

/** @type {import('vue').Ref<import('@/api/video.js').Cut | null>} */
const cut = ref(null);
const error = ref("");
const busy = ref(false);
const changing = ref(false);
const change = ref("");
const player = ref(null);
let timer = null;

async function load() {
  try {
    cut.value = (await getCut(props.companyId, props.orderId)).cut;
    error.value = "";
  } catch (e) {
    error.value = e.status === 404 ? "" : e.message;
  }
}

onMounted(() => {
  load();
  // The plan, the cut and the checks come from work in the background: look again for a while
  timer = setInterval(() => !busy.value && load(), 5000);
});
onBeforeUnmount(() => clearInterval(timer));

async function act(call) {
  busy.value = true;
  error.value = "";
  try {
    cut.value = (await call()).cut;
  } catch (e) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}

const approve = () => act(() => approveCut(props.companyId, props.orderId));
const final = () => act(() => makeFinal(props.companyId, props.orderId));
const editLine = (lineId, text) =>
  act(() => editScriptLine(props.companyId, props.orderId, lineId, text));
const pickVoice = (consentId) =>
  act(() => chooseVoice(props.companyId, props.orderId, consentId));
const rename = (names) =>
  act(() => nameSpeakers(props.companyId, props.orderId, names));

async function sendChange() {
  const text = change.value.trim();
  if (!text) return;
  await act(() => changeCut(props.companyId, props.orderId, text));
  change.value = "";
  changing.value = false;
}

const planning = computed(() => cut.value?.state === "planned");
const hasPlan = computed(() => Boolean(cut.value?.plan_text));
const waitingForPlan = computed(() => planning.value && !hasPlan.value);
const made = computed(() =>
  ["cut", "rendered", "checked", "final"].includes(cut.value?.state),
);
const videoFile = computed(
  () => cut.value?.final_file_id || cut.value?.preview_file_id,
);
const redChecks = computed(() =>
  (cut.value?.checks ?? []).filter((each) => !each.ok),
);

function clock(seconds) {
  const whole = Math.round(seconds ?? 0);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

function goTo(section) {
  if (player.value && section.start != null) {
    player.value.currentTime = section.start;
    player.value.play?.();
  }
}

const moments = computed(() => cut.value?.moments ?? []);
const isShorts = computed(() => moments.value.length > 0);
const clips = computed(() => cut.value?.clips ?? []);
// The card's last line, when Riya found fewer moments than were asked for
const fewer = computed(() =>
  (cut.value?.plan_text ?? "")
    .split("\n")
    .find((line) => line.startsWith("You asked for")),
);
const clipsRed = (clip) => clip.checks.filter((each) => !each.ok);

const links = computed(() =>
  (cut.value?.downloads ?? [])
    .filter((each) => each.key !== "video")
    .map((each) => ({
      ...each,
      href: cutDownloadUrl(props.companyId, props.orderId, each.key),
    })),
);
</script>

<template>
  <section
    class="cut"
    aria-label="The cut of this video"
  >
    <Message
      v-if="error"
      severity="warn"
    >
      {{ error }}
    </Message>

    <p v-if="!cut && !error">
      Nothing is cut yet. Ishaan starts when the doubts are answered.
    </p>

    <template v-if="cut">
      <p
        v-if="waitingForPlan"
        class="muted"
      >
        Ishaan is working out the plan...
      </p>

      <template v-if="planning && hasPlan">
        <h3 v-if="isShorts">
          Riya's moments
        </h3>
        <h3 v-else>
          Ishaan's plan
        </h3>
        <ol
          v-if="isShorts"
          class="moments"
        >
          <li
            v-for="moment in moments"
            :key="moment.number"
          >
            <strong>{{ moment.title }}</strong>
            <span class="muted">
              {{ clock(moment.start) }} to {{ clock(moment.end) }},
              {{ Math.round(moment.seconds) }} s
            </span>
            <span class="hook">Hook: {{ moment.hook }}</span>
            <span class="muted">{{ moment.first_words }}</span>
          </li>
        </ol>
        <p
          v-if="isShorts && fewer"
          class="muted"
        >
          {{ fewer }}
        </p>
        <p
          v-if="!isShorts"
          class="plan"
        >
          {{ cut.plan_text }}
        </p>
        <p
          v-if="cut.change"
          class="muted"
        >
          You asked: {{ cut.change }} Ishaan is planning again.
        </p>
        <div class="actions">
          <Button
            label="Approve the plan"
            :disabled="busy || Boolean(cut.change)"
            @click="approve"
          />
          <Button
            v-if="!changing"
            label="Change"
            severity="secondary"
            :disabled="busy"
            @click="changing = true"
          />
        </div>
        <template v-if="changing">
          <label for="cut-change">What should change? One sentence.</label>
          <Textarea
            id="cut-change"
            v-model="change"
            rows="2"
            auto-resize
          />
          <Button
            label="Plan again"
            :disabled="busy || !change.trim()"
            @click="sendChange"
          />
        </template>
      </template>

      <ToldBlock
        v-if="cut.told"
        :told="cut.told"
        :company-id="companyId"
        :order-id="orderId"
        :busy="busy"
        @edit-line="editLine"
        @choose-voice="pickVoice"
      />

      <TalkBlock
        v-if="cut.talk"
        :talk="cut.talk"
        :busy="busy"
        @rename="rename"
      />

      <p v-if="cut.state === 'approved'">
        The plan is approved. The cut is being made...
      </p>

      <template v-if="made">
        <h3>The cut</h3>
        <video
          v-if="videoFile"
          ref="player"
          class="player"
          :class="{ portrait: isShorts }"
          controls
          preload="metadata"
          :src="contentUrl(companyId, videoFile)"
        />
        <p
          v-else
          class="muted"
        >
          The preview is being made...
        </p>
        <p
          v-if="cut.total"
          class="muted"
        >
          About {{ clock(cut.total) }}
        </p>
        <ol class="sections">
          <li
            v-for="section in cut.sections"
            :key="section.title"
          >
            <button
              type="button"
              class="link-button"
              @click="goTo(section)"
            >
              {{ section.start != null ? clock(section.start) : "" }}
              {{ section.title }}
            </button>
          </li>
        </ol>

        <template v-if="isShorts && clips.length">
          <h3>The shorts</h3>
          <ul class="clips">
            <li
              v-for="clip in clips"
              :key="clip.number"
            >
              <strong>{{ clip.number }}. {{ clip.title }}</strong>
              <span class="muted">{{ Math.round(clip.seconds) }} s</span>
              <Tag
                v-if="clip.checks.length"
                :value="clipsRed(clip).length ? 'Not fine' : 'Fine'"
                :severity="clipsRed(clip).length ? 'danger' : 'success'"
              />
              <span
                v-for="line in clipsRed(clip)"
                :key="line.key"
                class="muted"
              >{{ line.reason }}</span>
              <a
                v-if="clip.file_id"
                :href="contentUrl(companyId, clip.file_id)"
                download
              >Download</a>
            </li>
          </ul>
        </template>

        <h3 v-if="cut.checks.length">
          Checks
        </h3>
        <ul class="checks">
          <li
            v-for="check in cut.checks"
            :key="check.key"
          >
            <Tag
              :value="check.ok ? 'Fine' : 'Not fine'"
              :severity="check.ok ? 'success' : 'danger'"
            />
            {{ check.reason }}
          </li>
        </ul>
        <Message
          v-if="redChecks.length"
          severity="warn"
        >
          Something is not right yet, so the final file waits.
        </Message>

        <template v-if="links.length">
          <h3>Downloads</h3>
          <ul class="downloads">
            <li
              v-for="link in links"
              :key="link.key"
            >
              <a
                :href="link.href"
                download
              >{{ link.label }}</a>
            </li>
            <li v-if="videoFile">
              <a
                :href="contentUrl(companyId, videoFile)"
                download
              >The video</a>
            </li>
          </ul>
        </template>

        <template v-if="cut.thumbnail">
          <h3>The thumbnail</h3>
          <img
            class="thumb"
            :src="contentUrl(companyId, cut.thumbnail.file_id)"
            alt="The thumbnail"
          >
          <p
            v-if="cut.thumbnail.text"
            class="muted"
          >
            {{ cut.thumbnail.text }}
          </p>
          <p class="muted">
            {{ cut.thumbnail.by_model ? 'Picked by Riya' : 'Picked by code' }}
          </p>
        </template>

        <template v-if="cut.titles">
          <h3>Title and words</h3>
          <CopyText
            :text="cut.titles.title"
            what="the title"
          />
          <CopyText
            :text="cut.titles.description"
            what="the description"
          />
          <CopyText
            :text="
              cut.titles.chapters
                .map((c) => `${clock(c.start)} ${c.title}`)
                .join('\n')
            "
            what="the chapters"
          />
          <CopyText
            :text="cut.titles.thumbnails.join('\n')"
            what="the picture texts"
          />
        </template>

        <Button
          v-if="cut.may_make_final"
          label="Make the final file"
          :disabled="busy"
          @click="final"
        />
        <p v-else-if="cut.final_pressed && !cut.final_file_id && cut.state !== 'final'">
          The final file is being made...
        </p>
      </template>
    </template>
  </section>
</template>

<style scoped>
.cut {
  display: grid;
  gap: 0.75rem;
}

.plan {
  font-size: 1.05rem;
  line-height: 1.5;
}

.actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.player {
  width: 100%;
  max-width: 640px;
  border-radius: 8px;
  background: #000;
}

.thumb {
  width: 100%;
  max-width: 480px;
  border-radius: 8px;
}

.player.portrait {
  width: auto;
  max-width: 100%;
  max-height: 70vh;
}

.moments,
.clips {
  display: grid;
  gap: 0.75rem;
  padding-left: 1.25rem;
}

.moments li,
.clips li {
  display: grid;
  gap: 0.15rem;
}

.sections,
.checks,
.downloads {
  display: grid;
  gap: 0.35rem;
  padding-left: 1.25rem;
}
</style>
