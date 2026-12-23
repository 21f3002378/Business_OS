<script setup>
/** Our own small drawings for the menu; no icon library is needed for so few. */
const DRAWINGS = {
  home: 'M3 11l9-7.5 9 7.5M5.5 9.5V20h13V9.5M9.5 20v-6h5v6',
  office: 'M4 20V5.5L12 3l8 2.5V20M2.5 20h19M8 8.5h2.5M13.500 8.5H16M8 12.5h2.5M13.500 12.5H16M10.500 20v-3.500h3V20',
  money: 'M7 5h10M7 9h10M15.500 5c0 6-4 7-8.500 7l7.500 7.500',
  stock: 'M3.500 8L12 3.500 20.500 8v8.500L12 21l-8.500-4.500zM3.500 8L12 12.500 20.500 8M12 12.500V21',
  clients: 'M9 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM2.500 20c.500-4 3-6 6.500-6s6 2 6.500 6M16 4.500a3.500 3.500 0 0 1 0 6.500M18 14.500c2 .800 3.200 2.700 3.500 5.500',
  control: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.500v5M9 14.500v5',
  work: 'M4.500 6.500l1.500 1.500 3-3M12 7h8M4.500 13.500l1.500 1.500 3-3M12 14h8M5 20h15',
  menu: 'M4 7h16M4 12h16M4 17h16',
  talk: 'M4 5h16v11H9l-5 4zM8 9h8M8 12.500h5',
  social: 'M20.500 3.500L3.500 10.500l6.500 3 3 6.500zM10 13.500l10.500-10',
}

defineProps({
  name: { type: String, required: true },
})
</script>

<template>
  <svg
    class="app-icon"
    viewBox="0 0 24 24"
    aria-hidden="true"
    focusable="false"
  >
    <path :d="DRAWINGS[name]" />
  </svg>
</template>

<style scoped>
.app-icon {
  flex: none;
  width: 1.375rem;
  height: 1.375rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}
</style>
