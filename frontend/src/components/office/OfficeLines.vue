<script setup>
import { nextTick, onBeforeUnmount, ref, useTemplateRef } from 'vue'

import { bow } from '@/lib/office.js'

/**
 * Lines between those who work together now, and the note that goes from desk to desk when
 * work is handed over. The office calls `place` whenever the picture moves.
 */

const props = defineProps({
  /** @type {import('vue').PropType<{ from_id: string, to_id: string }[]>} */
  pairs: { type: Array, required: true },
  /** Where the desk of somebody is on the screen now. */
  deskOf: { type: Function, required: true },
})

const svg = useTemplateRef('svg')
const notes = useTemplateRef('notes')
/** The handed-over work that is on its way. */
const flying = ref([])
const calm = window.matchMedia('(prefers-reduced-motion: reduce)')
let number = 0
let frame = 0

function place() {
  if (!svg.value) return
  for (const path of svg.value.querySelectorAll('path[data-from]')) {
    const a = props.deskOf(path.dataset.from)
    const b = props.deskOf(path.dataset.to)
    if (!a || !b) continue
    const top = bow(a, b)
    path.setAttribute('d', `M${a.x} ${a.y}Q${top.x} ${top.y} ${b.x} ${b.y - 6}`)
  }
}

function step(now) {
  const elements = notes.value?.children ?? []
  flying.value.forEach((note, index) => {
    note.began ??= now
    const part = Math.min(1, (now - note.began) / 1050)
    const soft = part < 0.5 ? 2 * part * part : 1 - (-2 * part + 2) ** 2 / 2
    const a = props.deskOf(note.from_id)
    const b = props.deskOf(note.to_id)
    note.over = part === 1
    if (!a || !b || !elements[index]) return
    const top = bow(a, b)
    const mix = (p, c, q) => (1 - soft) ** 2 * p + 2 * (1 - soft) * soft * c + soft ** 2 * q
    elements[index].style.transform =
      `translate(${mix(a.x, top.x, b.x)}px, ${mix(a.y, top.y, b.y)}px) rotate(${Math.sin(part * Math.PI * 2) * 9}deg)`
  })
  flying.value = flying.value.filter((note) => !note.over)
  frame = flying.value.length ? requestAnimationFrame(step) : 0
}

/**
 * A note goes once, because something really was handed over. With "less motion" nothing
 * flies; the line stays.
 * @param {{ from_id: string, to_id: string }} handover
 */
async function fly(handover) {
  if (calm.matches) return
  flying.value = [...flying.value, { ...handover, id: (number += 1) }]
  await nextTick()
  if (!frame) frame = requestAnimationFrame(step)
}

onBeforeUnmount(() => cancelAnimationFrame(frame))
defineExpose({ place, fly })
</script>

<template>
  <svg
    ref="svg"
    class="lines"
    aria-hidden="true"
  >
    <defs>
      <marker
        id="office-tip"
        viewBox="0 0 8 8"
        refX="6"
        refY="4"
        markerWidth="5"
        markerHeight="5"
        orient="auto"
      >
        <path d="M0 0L8 4L0 8z" />
      </marker>
    </defs>
    <path
      v-for="pair in pairs"
      :key="`${pair.from_id}>${pair.to_id}`"
      class="pair"
      :data-from="pair.from_id"
      :data-to="pair.to_id"
      marker-end="url(#office-tip)"
    />
  </svg>
  <div
    ref="notes"
    class="notes"
    aria-hidden="true"
  >
    <div
      v-for="note in flying"
      :key="note.id"
      class="flying-note"
    >
      <svg viewBox="0 0 24 18">
        <path d="M1 1h16l6 6v10H1z" />
        <path d="M17 1v6h6M5 8h8M5 12h12" />
      </svg>
    </div>
  </div>
</template>
