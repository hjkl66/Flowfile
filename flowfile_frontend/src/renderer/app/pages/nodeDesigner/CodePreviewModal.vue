<template>
  <div v-if="show" class="modal-overlay" @click="emit('close')">
    <div class="modal-container modal-large" @click.stop>
      <div class="modal-header">
        <h3 class="modal-title">{{ t("nodeDesigner.generatedCode") }}</h3>
        <button class="modal-close" @click="emit('close')">
          <i class="fa-solid fa-times"></i>
        </button>
      </div>
      <div class="modal-content">
        <div class="code-preview">
          <pre><code>{{ code }}</code></pre>
        </div>
      </div>
      <div class="modal-actions">
        <button class="btn btn-secondary" @click="copyCode">
          <i class="fa-solid fa-copy"></i>
          {{ t("nodeDesigner.copyCode") }}
        </button>
        <button class="btn btn-primary" @click="emit('close')">{{ t("common.close") }}</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";

const { t } = useI18n();

const props = defineProps<{
  show: boolean;
  code: string;
}>();

const emit = defineEmits<{
  (e: "close"): void;
}>();

function copyCode() {
  navigator.clipboard.writeText(props.code);
  alert(t("nodeDesigner.codeCopied"));
}
</script>

<style scoped>
.code-preview {
  background: var(--color-code-bg);
  border-radius: var(--border-radius-sm);
  overflow-x: auto;
}

.code-preview pre {
  margin: 0;
  padding: 1rem;
}

.code-preview code {
  font-family: var(--font-family-mono);
  font-size: 0.8125rem;
  color: var(--color-code-text);
  white-space: pre;
}
</style>
