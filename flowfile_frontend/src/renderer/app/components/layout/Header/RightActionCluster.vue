<script setup lang="ts">
// Keyboard shortcuts (Cmd+E, Cmd+,) reach this cluster via DesignerView's
// canvas event handlers binding `@run` / `@open-settings` to the
// rightCluster ref's exposed runFlow / openSettings methods.

import { useI18n } from "vue-i18n";
import { computed, ref, watch } from "vue";
import { useNodeStore } from "../../../stores/column-store";
import { useEditorStore } from "../../../stores/editor-store";
import { useDrawerStore } from "../../../stores/drawer-store";
import { useResultsStore } from "../../../stores/results-store";
import { runSummary as summarizeRun } from "../../../utils/runDiagnostics";
import { bottomDockOpen, closeBottomDock } from "../../../views/DesignerView/bottomDockState";
import { useUiConfigStore } from "../../../stores/ui-config-store";
import AiAssistantTrigger from "../../../features/ai/AiAssistantTrigger.vue";
import RunSummary from "../../../features/designer/editor/RunSummary.vue";
import RunButton from "./run.vue";
import PopOver from "../../../features/designer/editor/PopOver.vue";
import ShareLinkDialog from "../../sharing/ShareLinkDialog.vue";

const { t } = useI18n();

const nodeStore = useNodeStore();
const editorStore = useEditorStore();
const uiConfig = useUiConfigStore();

const runButton = ref<InstanceType<typeof RunButton> | null>(null);
const showShareLink = ref(false);

const drawer = useDrawerStore();
const results = useResultsStore();
const dockOpen = computed(
  () =>
    !drawer.dockCovered &&
    bottomDockOpen({
      showFlowResult: editorStore.showFlowResult,
      previewNodeId: drawer.previewNodeId,
      isShowingLogViewer: editorStore.isShowingLogViewer,
      tableOut: editorStore.isPoppedOut("table", nodeStore.flow_id),
      logsOut: editorStore.isPoppedOut("logs", nodeStore.flow_id),
    }),
);
const lastRun = computed(
  () =>
    summarizeRun(results.reportFor(nodeStore.flow_id), {
      clientStart: results.runClock[nodeStore.flow_id],
      starting: !!results.runPending[nodeStore.flow_id],
      statusLost: editorStore.runStatusLost,
    }).short,
);
const toggleLabel = computed(() => {
  if (dockOpen.value) return t("designerHeader.hideResults");
  return (
    t("designerHeader.showResults") +
    (lastRun.value ? `. ${t("designerHeader.lastRun")}: ${lastRun.value}` : "")
  );
});

const emit = defineEmits(["open-settings"]);

const toggleCodeGenerator = (): void => {
  nodeStore.toggleCodeGenerator();
};

const openSettings = (): void => {
  emit("open-settings");
};

const runFlow = (): void => {
  runButton.value?.runFlow();
};

const toggleResults = (): void => {
  if (dockOpen.value) {
    closeBottomDock({ drawer, editor: editorStore });
    return;
  }
  editorStore.hideLogViewerForThisRun = false;
  drawer.showResults();
};

const retryStatus = (): void => {
  void runButton.value?.checkStatusPolling();
};

// Results' empty state and lost-status line ask through the editor store.
watch(
  () => editorStore.runRequest,
  () => runFlow(),
);
watch(
  () => editorStore.retryStatusRequest,
  () => retryStatus(),
);

defineExpose({
  runFlow,
  openSettings,
});
</script>

<template>
  <div class="right-cluster">
    <ai-assistant-trigger />

    <pop-over :content="t('designerHeader.codeToggle')" placement="bottom">
      <button
        class="header-btn"
        data-tutorial="generate-code-btn"
        :class="{ 'is-on': nodeStore.showCodeGenerator }"
        :aria-label="
          nodeStore.showCodeGenerator ? t('designerHeader.codeHide') : t('designerHeader.codeShow')
        "
        :aria-pressed="nodeStore.showCodeGenerator"
        type="button"
        @click="toggleCodeGenerator"
      >
        <span class="material-icons" aria-hidden="true">code</span>
        <span class="header-btn__label">{{ t("workspaceTabs.code") }}</span>
      </button>
    </pop-over>

    <span class="header-sep" aria-hidden="true" />

    <pop-over :content="t('designerHeader.toggleResults')" placement="bottom">
      <button
        class="header-btn run-status-btn"
        data-tutorial="run-status-btn"
        :class="{ 'is-on': dockOpen }"
        type="button"
        :aria-label="toggleLabel"
        :aria-pressed="dockOpen"
        @click="toggleResults"
      >
        <RunSummary variant="chip" passive :icon-only="dockOpen" />
      </button>
    </pop-over>

    <pop-over :content="t('designerHeader.flowSettings')" placement="bottom">
      <button
        class="header-btn header-btn--icon"
        data-tutorial="settings-btn"
        type="button"
        :aria-label="t('designerHeader.flowSettings')"
        @click="openSettings"
      >
        <span class="material-icons" aria-hidden="true">tune</span>
      </button>
    </pop-over>

    <pop-over
      v-if="uiConfig.shareLinks"
      :content="t('designerHeader.shareLink')"
      placement="bottom"
    >
      <button
        class="header-btn header-btn--icon"
        type="button"
        :aria-label="t('designerHeader.shareLinkAria')"
        @click="showShareLink = true"
      >
        <span class="material-icons" aria-hidden="true">link</span>
      </button>
    </pop-over>

    <button
      v-if="editorStore.statusUnavailable && nodeStore.isRunning"
      type="button"
      class="header-btn"
      @click="retryStatus"
    >
      {{ t("designerHeader.retryStatus") }}
    </button>
    <pop-over :content="t('designerHeader.runFlow')" placement="bottom">
      <run-button ref="runButton" :flow-id="nodeStore.flow_id" data-tutorial="run-btn" />
    </pop-over>

    <share-link-dialog v-if="showShareLink" v-model="showShareLink" />
  </div>
</template>

<style scoped>
.right-cluster {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 100%;
  font-family: var(--font-family-base);
}
.run-status-btn {
  max-width: 220px;
}
.run-status-btn :deep(.run-summary .icon) {
  font-size: 18px;
}
@container designer-toolbar (max-width: 1040px) {
  .run-status-btn :deep(.run-summary .text) {
    display: none;
  }
}
</style>
