<template>
  <header class="designer-header">
    <div class="identity">
      <span class="breadcrumb"
        >{{ t("menu.nodeDesigner") }} <i class="fa-solid fa-chevron-right"
      /></span>
      <NodeIcon v-if="!store.codeOnly" :icon="store.nodeMetadata.node_icon" :size="24" />
      <button
        v-if="!store.codeOnly"
        class="node-title"
        :title="title"
        :aria-label="t('nodeDesigner.editNodeName')"
        @click="emit('settings')"
      >
        <span>{{ title }}</span>
        <i class="fa-solid fa-pen" aria-hidden="true" />
      </button>
      <span v-else class="node-title">{{ title }}</span>
      <button
        v-if="!store.codeOnly"
        type="button"
        class="btn btn-secondary settings-button"
        :class="{ 'is-on': settingsActive }"
        data-testid="designer-settings"
        :aria-label="t('aiSettings.nodeJsonName')"
        aria-controls="node-designer-inspector"
        :aria-pressed="settingsActive"
        :title="settingsActive ? t('nodeDesigner.hideNodeSettings') : t('nodeDesigner.showNodeSettings')"
        @click="emit('toggle-settings')"
      >
        <i class="fa-solid fa-sliders" aria-hidden="true" />
        <span class="settings-label-long">{{ t("aiSettings.nodeJsonName") }}</span>
        <span class="settings-label-short" aria-hidden="true">{{
          t("drawerCommon.settings")
        }}</span>
      </button>
      <span v-if="isDirty" class="dirty">{{ t("nodeDesigner.unsaved") }}</span>
    </div>
    <div class="actions">
      <button
        v-if="!store.codeOnly"
        type="button"
        class="ports-button"
        data-testid="designer-ports"
        :title="t('nodeDesigner.editIo')"
        aria-controls="node-designer-inspector"
        @click="emit('ports')"
      >
        {{ store.environment.kind === "kernel" ? t("nodeDesigner.kernelEnv") : t("nodeDesigner.localEnv") }} ·
        {{ t("nodeDesigner.inputCount", { count: store.nodeMetadata.number_of_inputs }) }}
        <i class="fa-solid fa-arrow-right" aria-hidden="true" />
        {{ t("nodeDesigner.outputCount", { count: store.nodeMetadata.number_of_outputs }) }}
      </button>
      <button
        type="button"
        class="btn btn-secondary"
        data-testid="test-run"
        :disabled="!canRun"
        :title="runTitle"
        @click="run"
      >
        <i v-if="store.dryRun.running" class="fa-solid fa-spinner fa-spin" aria-hidden="true" />
        <i v-else class="fa-solid fa-play" aria-hidden="true" />
        {{
          store.dryRun.running ? t("nodeDesigner.runningTestState") : t("nodeDesigner.runTest")
        }}
      </button>
      <button
        v-if="aiShown"
        type="button"
        class="btn btn-secondary"
        :class="{ 'is-on': chatBuilds }"
        data-testid="designer-build-ai"
        :aria-label="t('nodeDesigner.buildWithAi')"
        :disabled="store.codeOnly"
        :title="
          store.codeOnly
            ? t('nodeDesigner.buildWithAiCodeOnly')
            : t('nodeDesigner.buildWithAiHint')
        "
        @click="buildWithAi"
      >
        <i class="fa-solid fa-wand-magic-sparkles" aria-hidden="true" />
        <span class="build-ai-label">{{ t("nodeDesigner.buildWithAi") }}</span>
      </button>
      <el-dropdown trigger="click" placement="bottom-end">
        <button
          class="btn btn-icon btn-ghost"
          data-testid="designer-more"
          :aria-label="t('nbPanel.moreActions')"
        >
          <i class="fa-solid fa-ellipsis" />
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item data-testid="designer-new" @click="emit('new')">
              <i class="fa-solid fa-file" /> {{ t("nodeDesigner.new") }}
            </el-dropdown-item>
            <el-dropdown-item data-testid="designer-browse" @click="emit('browse')">
              <i class="fa-solid fa-folder-open" /> {{ t("nodeDesigner.browse") }}
            </el-dropdown-item>
            <el-dropdown-item data-testid="designer-view-code" @click="emit('view-code')">
              <i class="fa-solid fa-code" /> {{ t("nodeDesigner.viewGeneratedPython") }}
            </el-dropdown-item>
            <el-dropdown-item
              data-testid="designer-publish"
              :disabled="saving"
              @click="emit('publish')"
            >
              <i class="fa-solid fa-share-nodes" /> {{ t("nodeDesigner.publish") }}
            </el-dropdown-item>
            <HelpButton />
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <button
        class="btn btn-primary"
        data-testid="designer-save"
        :disabled="saving"
        @click="emit('save')"
      >
        <i class="fa-solid fa-floppy-disk" />
        {{ saving ? t("nodeDesigner.saving") : t("common.save") }}
      </button>
    </div>
  </header>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";
import { computed } from "vue";
import NodeIcon from "./NodeIcon.vue";
import { useNodeDesignerStore } from "@/stores/node-designer-store";
import { deliverToAssistant } from "@/features/assistant/assistantDelivery";
import { useAiSettingsStore } from "@/stores/ai-settings-store";
import { useAiStore } from "@/stores/ai-store";
import { useEditorStore } from "@/stores/editor-store";
import HelpButton from "./HelpButton.vue";
import { useDryRunTest } from "../composables/useDryRunTest";

const { t } = useI18n();

defineProps<{ isDirty: boolean; saving: boolean; settingsActive?: boolean }>();
const store = useNodeDesignerStore();
const title = computed(() =>
  store.codeOnly
    ? store.sourceFile || t("nodeDesigner.pythonFile")
    : store.nodeMetadata.node_name || t("nodeDesigner.untitled"),
);

const { run, canRun, isKernelEnv, selectedKernelId } = useDryRunTest();
const shortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘↵" : "Ctrl+Enter";
const runTitle = computed(() =>
  isKernelEnv.value && !selectedKernelId.value
    ? t("nodeDesigner.selectKernelInResult")
    : t("nodeDesigner.runNodeWithShortcut", { shortcut }),
);

// The node chip is the chat's, which may be in its own window.
const buildWithAi = () => void deliverToAssistant({ kind: "nodeChip" });
const aiSettings = useAiSettingsStore();
const aiShown = computed(() => !aiSettings.aiDisabled);
const aiStore = useAiStore();
const editorStore = useEditorStore();
// On while the assistant is open with the node chip in its row.
const chatBuilds = computed(
  () => editorStore.isAiOpen && aiStore.pageContext.some((c) => c.kind === "customNode"),
);

const emit = defineEmits<{
  (
    e:
      | "browse"
      | "new"
      | "view-code"
      | "publish"
      | "settings"
      | "toggle-settings"
      | "ports"
      | "save",
  ): void;
}>();
</script>

<style scoped>
.designer-header,
.identity,
.breadcrumb,
.actions,
.node-title {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
}
/* The identity shrinks to its basis before the actions wrap onto a second line. */
.designer-header {
  flex-wrap: wrap;
  column-gap: var(--spacing-4);
  row-gap: var(--spacing-2);
  min-height: 56px;
  padding: var(--spacing-2) var(--nd-gutter);
  box-sizing: border-box;
  border-bottom: 1px solid var(--color-border-primary);
  background: var(--color-background-primary);
}
.identity {
  flex: 1 1 14rem;
  min-width: 0;
}
.breadcrumb,
.dirty,
.actions,
.settings-button,
img {
  flex-shrink: 0;
}
.breadcrumb {
  color: var(--color-text-secondary);
  font-size: var(--font-size-base);
  gap: var(--spacing-3);
}
.breadcrumb i,
.node-title i {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}
.node-title,
.node-title span {
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.node-title {
  color: var(--color-text-primary);
  background: transparent;
  border: none;
  border-radius: var(--border-radius-sm);
  padding: 0;
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-semibold);
}
button.node-title {
  cursor: pointer;
}
button.node-title:hover i {
  color: var(--color-accent);
}
button.node-title:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}
.settings-button {
  height: 30px;
  padding-inline: var(--spacing-2-5);
}
.settings-button.is-on,
.settings-button.is-on:hover {
  background: var(--color-accent-subtle);
  border-color: var(--color-accent);
  color: var(--color-accent-dark);
}
.settings-label-short {
  display: none;
}
.dirty {
  color: var(--color-warning-dark);
  font-size: var(--font-size-sm);
}
.dirty::before {
  content: "";
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-right: var(--spacing-1);
  background: var(--color-warning);
}
.actions {
  margin-left: auto;
}
@container node-designer (max-width: 719px) {
  .breadcrumb {
    display: none;
  }
  .settings-label-long {
    display: none;
  }
  .settings-label-short {
    display: inline;
  }
}
.ports-button {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-1);
  height: 28px;
  padding: 0 var(--spacing-2);
  border: none;
  border-radius: var(--border-radius-md);
  background: transparent;
  color: var(--color-text-secondary);
  font: inherit;
  font-size: var(--font-size-sm);
  white-space: nowrap;
  cursor: pointer;
}
.ports-button:hover {
  background: var(--color-background-tertiary);
  color: var(--color-text-primary);
}
.ports-button:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: -2px;
}
@container node-designer (max-width: 899px) {
  .ports-button {
    display: none;
  }
}
/* With the assistant docked beside it, the node's name needs this room more. */
@container node-designer (max-width: 1099px) {
  .breadcrumb,
  .build-ai-label {
    display: none;
  }
}
</style>
