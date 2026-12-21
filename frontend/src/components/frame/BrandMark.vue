<script setup>
defineProps({
  size: { type: Number, default: 24 },
})
</script>

<template>
  <!-- Same drawing as public/favicon.svg -->
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 32 32"
    :width="size"
    :height="size"
    aria-hidden="true"
    focusable="false"
  >
    <rect
      width="32"
      height="32"
      rx="7"
      fill="var(--p-primary-color, #10b981)"
    />
    <path
      d="M9 23V9h7.5a4 4 0 0 1 0 8H9m7.5 0a3 3 0 0 1 0 6H9"
      fill="none"
      stroke="#fff"
      stroke-width="2.6"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </svg>
</template>
