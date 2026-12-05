<template>
  <span v-if="brain.active.value" class="brain-chip" :title="`Characters are thinking with ${brain.active.value.name}`">
    🧠 {{ brain.active.value.emoji }} {{ brain.active.value.name }}
  </span>
</template>

<script setup lang="ts">
const brain = useBrain()
onMounted(() => { if (!brain.brains.value.length) brain.load() })
</script>

<style scoped>
.brain-chip { background: #f3f0ff; color: #5f3dc4; border: 1px solid #d0bfff; padding: 0.25em 0.75em; border-radius: 999px; font-weight: 800; font-size: 0.85rem; }
</style>
