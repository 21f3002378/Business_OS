<script setup>
import { computed } from 'vue'

import { contentUrl } from '@/api/media.js'

/**
 * The picture of a post or of what may be posted: the photo, the first frame of a video, or a
 * calm box when the work was delivered as a link. Videos load only their first frame.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  /** 'video', 'clip' or 'photo' */
  kind: { type: String, default: 'video' },
  fileId: { type: String, default: null },
  /** What it shows, for a screen reader */
  label: { type: String, required: true },
  hasLink: { type: Boolean, default: false },
  small: { type: Boolean, default: false },
})

const url = computed(() => (props.fileId ? contentUrl(props.companyId, props.fileId) : null))
</script>

<template>
  <div
    class="post-picture"
    :class="{ small }"
  >
    <img
      v-if="url && kind === 'photo'"
      :src="url"
      :alt="label"
      loading="lazy"
    >
    <video
      v-else-if="url"
      :src="`${url}#t=0.1`"
      :aria-label="label"
      preload="metadata"
      muted
      playsinline
    />
    <span
      v-else-if="hasLink"
      class="empty"
    >Delivered as a link</span>
    <span
      v-else
      class="empty"
    >No picture yet</span>
  </div>
</template>

<style scoped>
.post-picture {
  flex: none;
  width: 100%;
  aspect-ratio: 16 / 10;
  overflow: hidden;
  border-radius: 0.6rem;
  background: var(--p-surface-100, #f1f1f1);
  display: flex;
  align-items: center;
  justify-content: center;
}
.post-picture.small {
  width: 5.5rem;
  aspect-ratio: 1;
}
img,
video {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.empty {
  padding: 0.5rem;
  color: var(--p-text-muted-color);
  font-size: 0.8rem;
  text-align: center;
}
</style>
