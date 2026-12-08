<script setup lang="ts">
// "Ask AI" toolbar button: toggles the AI sidebar (editorStore.isAiOpen).
// Its tooltip names Cmd+K, bound to the same toggle in Canvas.vue.

import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useEditorStore } from "../../stores/editor-store";

const editorStore = useEditorStore();
const { t } = useI18n();

const isOpen = computed(() => editorStore.isAiOpen);
const isMac = computed(
  () => typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform),
);
const shortcutLabel = computed(() => (isMac.value ? "⌘K" : "Ctrl+K"));

const handleClick = (event: MouseEvent): void => {
  event.preventDefault();
  event.stopPropagation();
  editorStore.toggleAiDrawer();
};
</script>

<template>
  <button
    class="header-btn"
    :class="{ 'is-on': isOpen }"
    type="button"
    :title="t('designerHeader.aiAssistant', { shortcut: shortcutLabel })"
    :aria-label="t('designerHeader.toggleAi')"
    :aria-pressed="isOpen"
    @click="handleClick"
  >
    <span class="material-icons" aria-hidden="true">auto_awesome</span>
    <span class="header-btn__label">{{ t("designerHeader.askAi") }}</span>
  </button>
</template>
