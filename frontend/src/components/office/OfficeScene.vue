<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, onUpdated, useTemplateRef, watch } from 'vue'

import './office.css'
import OfficeDesk from '@/components/office/OfficeDesk.vue'
import OfficeLines from '@/components/office/OfficeLines.vue'
import StateSign from '@/components/office/StateSign.vue'
import { useZoom } from '@/composables/useZoom.js'
import { deskOf, doorOf, drawOffice, headOf, signOf, UNIT } from '@/lib/drawOffice.js'
import { carriesItem, itemOfDrop } from '@/lib/catalogPick.js'
import { boundsOf, cardPlace, levelOf, newNotes } from '@/lib/office.js'

/**
 * The office as rooms: the floor, the walls and the figures are one drawing that moves as a
 * whole; names, room signs, lines and the small card lie above it and keep their size.
 */

const props = defineProps({
  plan: { type: Object, required: true },
  /** What lies on the counters: "boxes", "candles" or "screens". */
  goods: { type: String, default: 'boxes' },
  /** @type {import('vue').PropType<Record<string, object>>} by member id */
  looks: { type: Object, required: true },
  companyName: { type: String, required: true },
  /** Everybody who has a desk: { member, state, words, label } */
  desks: { type: Array, required: true },
  /** Every room: { id, name, state, number } */
  rooms: { type: Array, required: true },
  pairs: { type: Array, default: () => [] },
  /** What just went from desk to desk; a note flies for what is new. */
  recent: { type: Array, default: null },
  chosenId: { type: String, default: null },
  /** The title of a catalog item that is picked: then a room press puts it there (S45-10). */
  picking: { type: String, default: null },
})

const emit = defineEmits(['select', 'room', 'nothing', 'drop-item'])

/** A catalog item may be dropped on a room sign, or on the floor for a room of its own. */
function dragOver(event) {
  if (!carriesItem(event.dataTransfer)) return
  event.preventDefault()
  event.dataTransfer.dropEffect = 'copy'
}
function dropped(event, room = null) {
  const item = itemOfDrop(event.dataTransfer)
  if (!item) return
  event.preventDefault()
  event.stopPropagation()
  emit('drop-item', {
    item,
    target: room ? { kind: 'room', id: room.id, name: room.name } : { kind: 'floor' },
  })
}
const signLabel = (room) =>
  props.picking
    ? `${room.name}. Put ${props.picking} here.`
    : `${room.name}${room.number ? `, ${room.number.value} ${room.number.label}` : ''}. Show its conversations.`

const stage = useTemplateRef('stage')
const world = useTemplateRef('world')
const layer = useTemplateRef('layer')
const spot = useTemplateRef('spot')
const lines = useTemplateRef('lines')

const PAD = 700
const bounds = computed(() => boundsOf(props.plan))
const picture = computed(() =>
  drawOffice(props.plan, props.looks, props.companyName, props.goods),
)
const deskPlaces = computed(
  () => new Map(props.plan.rooms.flatMap((room) => room.desks.map((desk) => [desk.memberId, desk]))),
)
const roomPlaces = computed(() => new Map(props.plan.rooms.map((room) => [room.id, room])))
const youWait = computed(() => props.desks.some(({ state }) => state === 'waits_for_you'))

let zoom = null

/** From the drawing to the screen. */
const onScreen = ([x, y]) => {
  const { view } = zoom
  return { x: x * view.k + view.x, y: y * view.k + view.y }
}
const screenDesk = (id) => {
  if (!zoom) return null
  const desk = deskPlaces.value.get(id)
  return desk ? onScreen(deskOf(desk)) : null
}

function put(element, { x, y }) {
  element.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`
}

/** Everything above the drawing goes to its place; called while the picture moves. */
function place() {
  if (!zoom || !layer.value) return
  const perMetre = UNIT * zoom.view.k
  const level = levelOf(perMetre)
  const tiny = String(perMetre < 20)
  // Written only when it changes: every writing makes the browser look at all styles again
  if (stage.value.dataset.level !== level) stage.value.dataset.level = level
  if (stage.value.dataset.tiny !== tiny) stage.value.dataset.tiny = tiny
  for (const tag of layer.value.querySelectorAll('.tag[data-member-id]')) {
    const desk = deskPlaces.value.get(tag.dataset.memberId)
    if (desk) put(tag, onScreen(headOf(desk)))
  }
  for (const sign of layer.value.querySelectorAll('.room-sign')) {
    const room = roomPlaces.value.get(sign.dataset.room)
    if (room) put(sign, onScreen(signOf(room)))
  }
  const you = layer.value.querySelector('.tag.you')
  if (you) put(you, onScreen(doorOf(props.plan)))
  placeCard()
  lines.value?.place()
}

function placeCard() {
  const card = spot.value?.firstElementChild
  const desk = props.chosenId && deskPlaces.value.get(props.chosenId)
  if (!card || !desk) return
  const frame = { w: stage.value.clientWidth, h: stage.value.clientHeight }
  const size = { w: card.offsetWidth, h: card.offsetHeight }
  const others = [...deskPlaces.value]
    .filter(([id]) => id !== props.chosenId)
    .map(([, other]) => onScreen(headOf(other)))
  put(card, cardPlace(onScreen(headOf(desk)), size, frame, others))
}

/** The lamps and the lit floors, on the drawing itself. */
function light() {
  if (!world.value) return
  const working = new Set(
    props.desks.filter(({ state }) => state === 'working').map(({ member }) => member.id),
  )
  for (const group of world.value.querySelectorAll('[data-place]')) {
    group.classList.toggle('is-on', working.has(group.dataset.place))
  }
  const states = new Map(props.rooms.map((room) => [room.id, room.state]))
  for (const floor of world.value.querySelectorAll('[data-floor]')) {
    floor.classList.toggle('is-alert', states.get(floor.dataset.floor) === 'waits_for_you')
  }
}

/** A tap on the figure or the desk counts like a tap on the name. */
function tapped(point) {
  const reach = Math.max(34, UNIT * zoom.view.k * 1.1)
  let best = null
  for (const [id, desk] of deskPlaces.value) {
    const table = onScreen(deskOf(desk))
    const head = onScreen(headOf(desk))
    const far = Math.min(
      Math.hypot(point.x - table.x, point.y - table.y),
      Math.hypot(point.x - head.x, point.y - head.y - 22),
    )
    if (far < reach && (!best || far < best.far)) best = { id, far }
  }
  if (best) emit('select', best.id)
  else emit('nothing')
}

function start() {
  zoom?.destroy()
  zoom = useZoom({
    stage: stage.value,
    world: world.value,
    bounds: bounds.value,
    unit: UNIT,
    onMove: place,
    onTap: tapped,
  })
}

onMounted(() => {
  start()
  light()
  place()
})
onBeforeUnmount(() => zoom?.destroy())
onUpdated(() => {
  light()
  place()
})
// Somebody joined or left, or another company: the walls move
watch(picture, async () => {
  await nextTick()
  start()
  light()
  place()
})

let seen = null
watch(
  () => props.recent,
  async (recent) => {
    if (!recent) return
    const found = newNotes(recent, seen)
    seen = found.seen
    await nextTick()
    found.notes.forEach((note) => lines.value?.fly(note))
  },
  { immediate: true },
)
watch(() => props.companyName, () => (seen = null))

defineExpose({
  zoomBy: (factor) => zoom?.zoomBy(factor),
  showAll: () => zoom?.showAll(),
  /** Only as far as needed to see this desk. */
  reveal(id) {
    const desk = deskPlaces.value.get(id)
    if (!desk || !zoom) return
    const [x, y] = deskOf(desk)
    zoom.reveal({ x, y }, 130)
  },
  focusDesk: (id) => layer.value?.querySelector(`.tag[data-member-id="${id}"]`)?.focus(),
})
</script>

<template>
  <!-- A scene that is moved with the keys too: arrows, plus, minus, and 0 for everything -->
  <div
    ref="stage"
    class="stage"
    role="group"
    aria-label="The office. Arrow keys move it, plus and minus come nearer or go further, 0 shows all."
    tabindex="0"
    :data-picking="picking ? 'true' : null"
    @keydown.esc="chosenId && emit('nothing')"
    @dragover="dragOver"
    @drop="dropped($event)"
  >
    <div
      ref="world"
      class="world"
      aria-hidden="true"
    >
      <!-- eslint-disable vue/no-v-html -- drawn by lib/drawOffice.js, which escapes every name -->
      <svg
        :width="bounds.w + 2 * PAD"
        :height="bounds.h + 2 * PAD"
        :viewBox="`${bounds.x - PAD} ${bounds.y - PAD} ${bounds.w + 2 * PAD} ${bounds.h + 2 * PAD}`"
        :style="{ left: `${bounds.x - PAD}px`, top: `${bounds.y - PAD}px` }"
        v-html="picture"
      />
      <!-- eslint-enable vue/no-v-html -->
    </div>
    <div
      ref="layer"
      class="layer"
    >
      <OfficeLines
        ref="lines"
        :pairs="pairs"
        :desk-of="screenDesk"
      />
      <div class="signs">
        <button
          v-for="room in rooms"
          :key="room.id"
          type="button"
          class="room-sign"
          :class="`is-${room.state}`"
          :data-room="room.id"
          :aria-label="signLabel(room)"
          @click="emit('room', room.id)"
          @dragover="dragOver"
          @drop="dropped($event, room)"
        >
          <b class="far-name"><StateSign :state="room.state" />{{ room.name }}</b>
          <span v-if="room.number"><b>{{ room.number.value }}</b> {{ room.number.label }}</span>
        </button>
      </div>
      <div class="tags">
        <OfficeDesk
          v-for="desk in desks"
          :key="desk.member.id"
          :member="desk.member"
          :state="desk.state"
          :words="desk.words"
          :label="desk.label"
          :chosen="desk.member.id === chosenId"
          @click="emit('select', desk.member.id)"
        />
        <div
          class="tag you"
          :class="{ 'is-waits_for_you': youWait }"
        >
          <b>You</b>
        </div>
      </div>
      <div
        ref="spot"
        class="card-spot"
        data-still
      >
        <slot name="card" />
      </div>
    </div>
  </div>
</template>
