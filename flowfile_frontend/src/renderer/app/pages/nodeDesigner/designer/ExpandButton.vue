<template>
  <button
    type="button"
    class="btn btn-sm btn-icon btn-ghost expand-button"
    :data-testid="`expand-${part}`"
    :aria-pressed="on"
    :aria-label="on ? t('nodeDesigner.restoreLayout') : expandLabel"
    :title="on ? t('nodeDesigner.restoreLayoutEsc') : expandLabel"
    @click="store.expanded = on ? null : part"
  >
    <i
      class="fa-solid"
      :class="on ? 'fa-down-left-and-up-right-to-center' : 'fa-up-right-and-down-left-from-center'"
      aria-hidden="true"
    />
  </button>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";
import { computed } from "vue";
import { useNodeDesignerStore } from "@/stores/node-designer-store";

const { t } = useI18n();
const props = defineProps<{ part: "form" | "code" | "result"; label: string }>();
const store = useNodeDesignerStore();
const on = computed(() => store.expanded === props.part);
const expandLabel = computed(() => t("nodeDesigner.expandLayout", { label: props.label }));
</script>

<style scoped>
.expand-button {
  color: var(--color-text-tertiary);
}
.expand-button[aria-pressed="true"] {
  color: var(--color-accent);
}
</style>
