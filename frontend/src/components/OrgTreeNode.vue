<script setup>
import MemberKindTag from '@/components/MemberKindTag.vue'

defineProps({
  /** @type {import('vue').PropType<import('@/lib/orgTree.js').OrgNode>} */
  node: { type: Object, required: true },
})

const emit = defineEmits({
  /** @param {string} memberId */
  select: (memberId) => typeof memberId === 'string',
})
</script>

<template>
  <li class="org-node">
    <button
      type="button"
      class="member-card"
      :data-member-id="node.member.id"
      @click="emit('select', node.member.id)"
    >
      <span class="member-name">{{ node.member.display_name }}</span>
      <span class="member-title">{{ node.member.title }}</span>
      <span class="member-meta">
        <MemberKindTag :kind="node.member.kind" />
        <span
          v-if="node.department"
          class="member-department"
        >{{ node.department.name }}</span>
      </span>
    </button>
    <ul
      v-if="node.children.length"
      class="org-children"
    >
      <OrgTreeNode
        v-for="child in node.children"
        :key="child.member.id"
        :node="child"
        @select="emit('select', $event)"
      />
    </ul>
  </li>
</template>
