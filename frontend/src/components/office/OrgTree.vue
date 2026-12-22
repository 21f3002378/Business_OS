<script>
/**
 * What everybody does now, for the cards and the arrows.
 * @typedef {object} Now
 * @property {Map<string, import('@/api/live.js').MemberNow>} members
 * @property {(import('@/api/live.js').Handover & { more: number })[]} pairs
 * @property {(memberId: string) => string} nameOf
 */
</script>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import OrgTreeNode from '@/components/office/OrgTreeNode.vue'

const props = defineProps({
  /** @type {import('vue').PropType<import('@/lib/orgTree.js').OrgNode[]>} */
  roots: { type: Array, required: true },
  /** @type {import('vue').PropType<Now | null>} */
  live: { type: Object, default: null },
  /**
   * Who takes part in the process the owner looks at, by member id: "1 and 3".
   * @type {import('vue').PropType<Map<string, string> | null>}
   */
  parts: { type: Map, default: null },
})

const emit = defineEmits({
  /** @param {string} memberId */
  select: (memberId) => typeof memberId === 'string',
  /** @param {string} taskId */
  open: (taskId) => typeof taskId === 'string',
})

/** @type {import('vue').Ref<HTMLElement | null>} */
const canvas = ref(null)
/** One line from each card to the words above the card of who was asked. */
const arrows = ref([])

// The camera: how big the chart is drawn (the buttons, Ctrl and the wheel, the keys)
const LEAST = 0.3
const MOST = 2.5
const STEP = 1.25
const scale = ref(1)
const natural = ref({ width: 0, height: 0 })
/** @type {import('vue').Ref<HTMLElement | null>} */
const frame = ref(null)
const percent = computed(() => `${Math.round(scale.value * 100)}%`)

/** @param {number} value */
function zoomTo(value) {
  scale.value = Math.min(MOST, Math.max(LEAST, Math.round(value * 100) / 100))
  nextTick(draw)
}
const zoomIn = () => zoomTo(scale.value * STEP)
const zoomOut = () => zoomTo(scale.value / STEP)

/** Everything in view; on a phone the names stay readable (80% at least), the head in the middle. */
function fit() {
  if (!frame.value || !natural.value.width) return
  const narrow = frame.value.clientWidth < 600
  const wanted = Math.min(1, frame.value.clientWidth / natural.value.width)
  zoomTo(Math.max(wanted, narrow ? 0.8 : LEAST))
  nextTick(() => {
    frame.value.scrollLeft = (frame.value.scrollWidth - frame.value.clientWidth) / 2
    frame.value.scrollTop = 0
  })
}

/** @param {WheelEvent} event */
function wheel(event) {
  if (!event.ctrlKey) return
  event.preventDefault()
  zoomTo(scale.value * (event.deltaY < 0 ? STEP : 1 / STEP))
}

const MOVE = 80
/** @param {KeyboardEvent} event */
function key(event) {
  if (event.target !== frame.value) return
  const keys = {
    '+': zoomIn,
    '=': zoomIn,
    '-': zoomOut,
    0: fit,
    ArrowLeft: () => (frame.value.scrollLeft -= MOVE),
    ArrowRight: () => (frame.value.scrollLeft += MOVE),
    ArrowUp: () => (frame.value.scrollTop -= MOVE),
    ArrowDown: () => (frame.value.scrollTop += MOVE),
  }
  if (!keys[event.key]) return
  event.preventDefault()
  keys[event.key]()
}

// Dragging the chart moves it (the cards stay buttons: a press without a move still selects)
let drag = null
/** @param {PointerEvent} event */
function dragStart(event) {
  if (event.button !== 0 || event.target.closest('button, a, input')) return
  drag = { x: event.clientX, y: event.clientY, left: frame.value.scrollLeft, top: frame.value.scrollTop }
}
/** @param {PointerEvent} event */
function dragMove(event) {
  if (!drag) return
  frame.value.scrollLeft = drag.left - (event.clientX - drag.x)
  frame.value.scrollTop = drag.top - (event.clientY - drag.y)
}
const dragEnd = () => {
  drag = null
}

function draw() {
  if (!canvas.value) return
  const origin = canvas.value.getBoundingClientRect()
  arrows.value = [...canvas.value.querySelectorAll('[data-ask-from]')].flatMap((ask) => {
    const card = canvas.value.querySelector(`[data-member-id="${ask.dataset.askFrom}"]`)
    if (!card) return []
    const from = card.getBoundingClientRect()
    const to = ask.getBoundingClientRect()
    const below = to.top >= from.bottom
    // The boxes are measured on the screen, the lines are drawn in the chart's own size
    const k = scale.value
    const x1 = (from.left + from.width / 2 - origin.left) / k
    const y1 = ((below ? from.bottom : from.top) - origin.top) / k
    const x2 = (to.left + to.width / 2 - origin.left) / k
    const y2 = (to.top - origin.top) / k
    // Down to somebody below; over the top to somebody beside or above
    const bend = below ? (y2 - y1) / 2 : -40
    const path = `M ${x1} ${y1} C ${x1} ${y1 + bend}, ${x2} ${y2 - Math.abs(bend)}, ${x2} ${y2 - 3}`
    return [{ key: `${ask.dataset.askFrom}-${x2}-${y2}`, path }]
  })
}

// The words on the cards change their height, so every change can move the lines
watch(
  () => [props.roots, props.live, props.parts],
  () => nextTick(draw),
)
const observer = new ResizeObserver(() => {
  natural.value = { width: canvas.value.offsetWidth, height: canvas.value.offsetHeight }
  draw()
})
onMounted(() => {
  observer.observe(canvas.value)
  draw()
  natural.value = { width: canvas.value.offsetWidth, height: canvas.value.offsetHeight }
  // A chart that is wider than the page starts with whoever is at the top, in the middle
  frame.value.scrollLeft = (frame.value.scrollWidth - frame.value.clientWidth) / 2
})
onBeforeUnmount(() => observer.disconnect())
</script>

<template>
  <div class="org-wrap">
    <div
      class="org-bar"
      role="group"
      aria-label="Zoom the chart"
    >
      <button
        type="button"
        aria-label="Zoom out"
        :disabled="scale <= LEAST"
        @click="zoomOut"
      >
        −
      </button>
      <span
        class="org-percent"
        aria-live="polite"
      >{{ percent }}</span>
      <button
        type="button"
        aria-label="Zoom in"
        :disabled="scale >= MOST"
        @click="zoomIn"
      >
        +
      </button>
      <button
        type="button"
        @click="fit"
      >
        Fit
      </button>
    </div>
    <div
      ref="frame"
      class="org-chart"
      tabindex="0"
      aria-label="Chart of who leads whom. Plus and minus zoom, arrows move, 0 fits all."
      @wheel="wheel"
      @keydown="key"
      @pointerdown="dragStart"
      @pointermove="dragMove"
      @pointerup="dragEnd"
      @pointerleave="dragEnd"
    >
      <div
        class="org-sizer"
        :style="{ width: natural.width * scale + 'px', height: natural.height * scale + 'px' }"
      >
        <div
          ref="canvas"
          class="org-canvas"
          :style="{ transform: `scale(${scale})`, transformOrigin: '0 0' }"
        >
          <ul class="org-roots">
            <OrgTreeNode
              v-for="node in roots"
              :key="node.member.id"
              :node="node"
              :live="live"
              :parts="parts"
              @select="emit('select', $event)"
              @open="emit('open', $event)"
            />
          </ul>
          <!-- The words say it already, so a screen reader can skip the lines -->
          <svg
            v-if="arrows.length"
            class="org-arrows"
            aria-hidden="true"
          >
            <defs>
              <marker
                id="org-arrow"
                viewBox="0 0 8 8"
                refX="6"
                refY="4"
                markerWidth="7"
                markerHeight="7"
                orient="auto"
              >
                <path d="M 0 0 L 8 4 L 0 8 z" />
              </marker>
            </defs>
            <path
              v-for="arrow in arrows"
              :key="arrow.key"
              :d="arrow.path"
              marker-end="url(#org-arrow)"
            />
          </svg>
        </div>
      </div>
    </div>
  </div>
</template>

<!-- Not scoped: the same rules style every level of the recursive OrgTreeNode. -->
<style>
.org-chart {
  --org-line: var(--p-surface-300);
  --org-gap: 2rem;

  overflow: auto;
  padding: 0.5rem 0 1rem;
  cursor: grab;
}

.org-chart:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

.org-wrap .org-bar {
  display: flex;
  gap: 0.5rem;
  align-items: center;
  justify-content: flex-end;
  padding-bottom: 0.25rem;
}

.org-wrap .org-bar button {
  min-width: 2.25rem;
  min-height: 2.25rem;
  border: 1px solid var(--p-surface-300);
  border-radius: 0.5rem;
  background: var(--p-content-background, #fff);
  font: inherit;
  cursor: pointer;
}

.org-wrap .org-bar button:disabled {
  opacity: 0.4;
  cursor: default;
}

.org-wrap .org-percent {
  min-width: 3rem;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.org-chart .org-canvas {
  position: relative;
  width: max-content;
  min-width: 100%;
}

.org-chart .org-arrows {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
  pointer-events: none;
}

.org-chart .org-arrows > path {
  fill: none;
  stroke: var(--p-primary-color);
  stroke-width: 2;
  stroke-dasharray: 6 5;
  animation: org-flow 0.8s linear infinite;
}

.org-chart .org-arrows marker path {
  fill: var(--p-primary-color);
}

@keyframes org-flow {
  to {
    stroke-dashoffset: -11;
  }
}

@media (prefers-reduced-motion: reduce) {
  .org-chart .org-arrows > path {
    animation: none;
  }
}

/* People without a team of their own stand below each other, not in a long row */
.org-chart .org-stack {
  flex-direction: column;
  gap: 0.5rem;
  padding-top: 0;
}

.org-chart .org-stack > li {
  padding: 0;
}

/* Who was asked for what: on the line down to the card */
.org-chart .org-person {
  position: relative;
}

.org-chart .asks {
  position: absolute;
  z-index: 1;
  bottom: calc(100% - 0.375rem);
  left: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 12rem;
  transform: translateX(-50%);
}

.org-chart .ask {
  max-width: 100%;
  padding: 0.0625rem 0.5rem;
  border: 1px solid var(--p-primary-color);
  border-radius: 999px;
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font: inherit;
  font-size: 0.75rem;
  cursor: pointer;
}

.org-chart .ask:hover {
  background: var(--p-primary-100);
}

.org-chart .ask:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

/* The arrow shows who asked; on a phone there is none */
.org-chart .ask-from {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.org-chart .member-now {
  margin-top: 0.375rem;
  padding-top: 0.375rem;
  border-top: 1px solid var(--p-content-border-color);
  width: 100%;
  color: var(--p-text-muted-color);
  font-size: 0.8125rem;
  overflow-wrap: anywhere;
}

.org-chart .member-card.is-working,
.org-chart .member-card.is-with_colleagues {
  border-color: var(--p-primary-color);
}

.org-chart .member-card.is-working .member-now {
  color: var(--p-primary-700);
  font-weight: 500;
}

.org-chart .member-card.is-waits_for_you,
.org-chart .member-card.is-needs_help {
  border-color: var(--p-amber-500);
  background: var(--p-amber-50);
}

.org-chart .member-card.is-waits_for_you .member-now,
.org-chart .member-card.is-needs_help .member-now {
  color: var(--p-amber-900);
  font-weight: 600;
}

/* A process is chosen: the others stay readable, but step back */
.org-chart .member-card.is-aside {
  opacity: 0.55;
}

.org-chart .member-card.is-part {
  border: 2px solid var(--p-primary-color);
}

.org-chart .member-part {
  margin-bottom: 0.25rem;
  padding: 0.0625rem 0.5rem;
  border-radius: 999px;
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  font-size: 0.75rem;
  font-weight: 600;
}

.org-chart ul {
  display: flex;
  justify-content: center;
  position: relative;
  margin: 0;
  padding: var(--org-gap) 0 0;
  list-style: none;
}

.org-chart .org-roots {
  width: max-content;
  min-width: 100%;
  padding-top: 0;
}

.org-chart li {
  display: flex;
  flex-direction: column;
  align-items: center;
  position: relative;
  padding: var(--org-gap) 0.375rem 0;
}

.org-chart .org-roots > li {
  padding-top: 0;
}

/* Reporting lines: a line down from each manager, a rail across the row,
   and a short line down to each card. An only child needs just the first. */
.org-chart .org-children::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  height: var(--org-gap);
  border-left: 1px solid var(--org-line);
}

.org-chart .org-children > li::before,
.org-chart .org-children > li::after {
  content: '';
  position: absolute;
  top: 0;
  right: 50%;
  width: 50%;
  height: var(--org-gap);
  border-top: 1px solid var(--org-line);
}

.org-chart .org-children > li::after {
  right: auto;
  left: 50%;
  border-left: 1px solid var(--org-line);
}

.org-chart .org-children > li:first-child::before,
.org-chart .org-children > li:last-child::after {
  border: 0 none;
}

.org-chart .org-children > li:last-child::before {
  border-right: 1px solid var(--org-line);
  border-radius: 0 6px 0 0;
}

.org-chart .org-children > li:first-child::after {
  border-radius: 6px 0 0 0;
}

.org-chart .org-children > li:only-child {
  padding-top: 0;
}

.org-chart .org-children > li:only-child::before,
.org-chart .org-children > li:only-child::after {
  display: none;
}

.org-chart .member-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.125rem;
  width: 12rem;
  padding: 0.75rem 1rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
  background: var(--p-content-background);
  box-shadow: 0 1px 2px rgb(0 0 0 / 0.05);
  color: inherit;
  font: inherit;
  text-align: center;
  cursor: pointer;
}

.org-chart .member-card:hover {
  border-color: var(--p-primary-color);
}

.org-chart .member-card:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

.org-chart .member-name {
  font-weight: 600;
}

.org-chart .member-title {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.org-chart .member-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
  margin-top: 0.375rem;
  color: var(--p-text-muted-color);
  font-size: 0.8125rem;
}

/* Phones: an indented list instead of a wide chart. */
@media (max-width: 40rem) {
  .org-chart .org-canvas {
    width: auto;
  }

  .org-chart .org-arrows {
    display: none;
  }

  .org-chart .asks {
    position: static;
    align-items: flex-start;
    width: auto;
    margin-bottom: 0.25rem;
    transform: none;
  }

  .org-chart .ask {
    text-align: left;
  }

  .org-chart .ask-from {
    position: static;
    width: auto;
    height: auto;
    clip-path: none;
  }

  .org-chart ul,
  .org-chart .org-roots {
    display: block;
    width: auto;
    padding: 0;
  }

  .org-chart .org-children {
    margin-left: 0.75rem;
    padding-left: 0.75rem;
    border-left: 1px solid var(--org-line);
  }

  .org-chart li,
  .org-chart .org-roots > li,
  .org-chart .org-children > li:only-child {
    display: block;
    padding: 0.5rem 0 0;
  }

  .org-chart .org-children > li::before,
  .org-chart .org-children > li::after,
  .org-chart .org-children::before {
    display: none;
  }

  .org-chart .member-card {
    align-items: flex-start;
    width: 100%;
    text-align: left;
  }

  .org-chart .member-meta {
    justify-content: flex-start;
  }
}
</style>
