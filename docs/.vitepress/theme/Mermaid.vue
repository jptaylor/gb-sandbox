<!-- Draws a ```mermaid block. config.mjs turns each one into this. -->
<script setup>
import { onMounted, ref, useId, watch } from "vue";
import { useData } from "vitepress";

const props = defineProps({ code: String });
const { isDark } = useData();
const id = `mermaid-${useId()}`;
const svg = ref("");

async function draw() {
  const { default: mermaid } = await import("mermaid"); // large, so only pages with a diagram load it
  mermaid.initialize({ startOnLoad: false, theme: isDark.value ? "dark" : "neutral" });
  svg.value = (await mermaid.render(id, decodeURIComponent(props.code))).svg;
}

onMounted(draw);
watch([isDark, () => props.code], draw);
</script>

<template>
  <div class="mermaid" v-html="svg" />
</template>

<style scoped>
.mermaid {
  margin: 16px 0;
  overflow-x: auto;
}
</style>
