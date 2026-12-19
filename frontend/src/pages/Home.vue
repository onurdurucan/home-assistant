<script setup>
import { Head } from '@inertiajs/vue3'

defineProps({
  homeAssistantUrl: { type: String, required: true },
  tokenConfigured: { type: Boolean, required: true },
})
</script>

<template>
  <Head title="Home" />
  <main>
    <h1>Home</h1>
    <p v-if="homeAssistantUrl">
      <a :href="homeAssistantUrl">Open Home Assistant</a>
    </p>
    <p v-else>Set <code>HA_URL</code> in <code>.env</code> to link Home Assistant.</p>
    <p v-if="tokenConfigured">An access token is set.</p>
    <p v-else>No access token yet. Add <code>HA_TOKEN</code> to <code>.env</code>.</p>
  </main>
</template>
