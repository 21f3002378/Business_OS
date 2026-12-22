<script setup>
import { computed } from 'vue'

import MemberKindTag from '@/components/common/MemberKindTag.vue'
import { nowSentence } from '@/lib/live.js'

const props = defineProps({
  /** @type {import('vue').PropType<import('@/lib/orgTree.js').OrgNode>} */
  node: { type: Object, required: true },
  /**
   * What everybody does now, and who asked whom. Without it only the chart is drawn.
   * @type {import('vue').PropType<import('@/components/office/OrgTree.vue').Now | null>}
   */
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

/** One leaf beside the others is fine; several people make the chart too wide. */
const people = computed(() => {
  const leaves = props.node.children.filter(
    (child) => child.member.kind === 'human' && !child.children.length,
  )
  return leaves.length > 1 ? leaves : []
})
const inRow = computed(() => props.node.children.filter((child) => !people.value.includes(child)))

const now = computed(() => props.live?.members.get(props.node.member.id) ?? null)
const part = computed(() => props.parts?.get(props.node.member.id) ?? null)
const asked = computed(
  () => props.live?.pairs.filter((pair) => pair.to_id === props.node.member.id) ?? [],
)
</script>

<template>
  <li class="org-node">
    <div class="org-person">
      <div
        v-if="asked.length"
        class="asks"
      >
        <button
          v-for="pair in asked"
          :key="pair.task_id"
          type="button"
          class="ask"
          :data-ask-from="pair.from_id"
          @click="emit('open', pair.task_id)"
        >
          <span class="ask-from">{{ live.nameOf(pair.from_id) }}</span>
          {{ `asked for ${pair.title}${pair.more ? ` and ${pair.more} more` : ''}` }}
        </button>
      </div>
      <button
        type="button"
        class="member-card"
        :class="[now && `is-${now.state}`, parts && (part ? 'is-part' : 'is-aside')]"
        :data-member-id="node.member.id"
        @click="emit('select', node.member.id)"
      >
        <span
          v-if="part"
          class="member-part"
        >Step {{ part }}</span>
        <span class="member-name">{{ node.member.display_name }}</span>
        <span class="member-title">{{ node.member.title }}</span>
        <span class="member-meta">
          <MemberKindTag :kind="node.member.kind" />
          <span
            v-if="node.department"
            class="member-department"
          >{{ node.department.name }}</span>
        </span>
        <span
          v-if="now"
          class="member-now"
        >{{ nowSentence(now, live.nameOf) }}{{ now.more ? ` (and ${now.more} more)` : '' }}</span>
      </button>
    </div>
    <ul
      v-if="node.children.length"
      class="org-children"
    >
      <OrgTreeNode
        v-for="child in inRow"
        :key="child.member.id"
        :node="child"
        :live="live"
        :parts="parts"
        @select="emit('select', $event)"
        @open="emit('open', $event)"
      />
      <li v-if="people.length">
        <ul class="org-stack">
          <OrgTreeNode
            v-for="child in people"
            :key="child.member.id"
            :node="child"
            :live="live"
            :parts="parts"
            @select="emit('select', $event)"
            @open="emit('open', $event)"
          />
        </ul>
      </li>
    </ul>
  </li>
</template>
