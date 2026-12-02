<template>
  <div class="node-designer-container">
    <DesignerHeader
      :node-name="store.nodeMetadata.node_name"
      :is-dirty="store.isDirty"
      :saving="saving"
      @browse="openBrowser"
      @new="handleNew"
      @view-code="handleViewCode"
      @publish="handlePublish"
      @save="handleSave"
    />

    <el-alert
      v-if="store.restoreAvailable"
      type="info"
      class="restore-banner"
      :closable="false"
      show-icon
    >
      <template #title>
        <span>{{ t("nodeDesigner.restoreBanner") }}</span>
        <button class="btn btn-sm btn-primary" @click="store.restore()">
          {{ t("nodeDesigner.restore") }}
        </button>
        <button class="btn btn-sm btn-secondary" @click="store.discardDraft()">
          {{ t("nodeDesigner.discard") }}
        </button>
      </template>
    </el-alert>

    <div class="designer-layout">
      <MetadataPanel />
      <WorkspaceTabs :extensions="autocompletion.extensions" />
    </div>

    <CodePreviewModal
      :show="showPreviewModal"
      :code="previewedCode"
      @close="showPreviewModal = false"
    />

    <NodeBrowserModal
      :show="browser.showNodeBrowser.value"
      :nodes="browser.customNodes.value"
      :loading="browser.loadingNodes.value"
      :viewing-node-code="browser.viewingNodeCode.value"
      :viewing-node-name="browser.viewingNodeName.value"
      :read-only-extensions="autocompletion.readOnlyExtensions"
      :current-file="store.sourceFile"
      :community-nodes="browser.communityByFile.value"
      @close="browser.closeNodeBrowser()"
      @view-node="browser.viewCustomNode($event)"
      @back="browser.backToNodeList()"
      @edit="handleEdit"
      @duplicate="handleDuplicate"
      @delete="handleDelete"
    />

    <PublishBundleModal
      :show="showPublishModal"
      :file-name="publishFileName"
      @close="showPublishModal = false"
    />
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { useI18n } from "vue-i18n";
import { translateServerMessage } from "../i18n/serverMessages";

import DesignerHeader from "./nodeDesigner/designer/DesignerHeader.vue";
import MetadataPanel from "./nodeDesigner/designer/MetadataPanel.vue";
import WorkspaceTabs from "./nodeDesigner/designer/WorkspaceTabs.vue";
import CodePreviewModal from "./nodeDesigner/CodePreviewModal.vue";
import NodeBrowserModal from "./nodeDesigner/NodeBrowserModal.vue";
import PublishBundleModal from "./nodeDesigner/PublishBundleModal.vue";

import { useNodeDesignerStore } from "@/stores/node-designer-store";
import { usePolarsAutocompletion } from "./nodeDesigner/composables";
import { useNodeBrowser } from "./nodeDesigner/composables/useNodeBrowser";
import { duplicateNode, loadNodeForEdit, previewCode, saveNode } from "./nodeDesigner/loadSave";
import { deleteCustomNode } from "../api/nodeDesigner";

const { t } = useI18n();
const store = useNodeDesignerStore();
const browser = useNodeBrowser();
const autocompletion = usePolarsAutocompletion(
  () => store.sections,
  () => store.codeOnly,
  () => store.environment.kind === "kernel",
);

const saving = ref(false);
const showPreviewModal = ref(false);
const previewedCode = ref("");
const showPublishModal = ref(false);
const publishFileName = ref("");

const route = useRoute();
const router = useRouter();

/** Opens a linked node file; on failure says so and resolves false, leaving the node on screen. */
async function openLinkedFile(openFile: string): Promise<boolean> {
  try {
    await loadNodeForEdit(openFile);
    return true;
  } catch (e: unknown) {
    const err = e as { message?: string };
    ElMessage.error(`Failed to open node: ${err.message || "error"}`);
    return false;
  }
}

onMounted(() => {
  store.initialize();
  window.addEventListener("beforeunload", handleBeforeUnload);
  // Deep link from the catalog's Custom Nodes tab and the global search (?openFile=<file.py>).
  const openFile = route.query.openFile;
  if (typeof openFile !== "string" || !openFile) return;
  void openLinkedFile(openFile).then((opened) => {
    if (opened || route.name !== "nodeDesigner" || route.query.openFile !== openFile) return;
    void router.replace({ query: { ...route.query, openFile: store.sourceFile ?? undefined } });
  });
});

// The same link followed while the designer is already open reuses this page.
onBeforeRouteUpdate(async (to) => {
  const openFile = to.query.openFile;
  if (typeof openFile !== "string" || !openFile || openFile === store.sourceFile) return true;
  if (!(await confirmDiscardChanges())) return false;
  return openLinkedFile(openFile);
});

// ?openFile= names the node on screen, so following a link to it again is never a no-op navigation.
watch(
  () => store.sourceFile,
  (sourceFile) => {
    const linked = typeof route.query.openFile === "string" ? route.query.openFile : null;
    if (route.name !== "nodeDesigner" || linked === (sourceFile ?? null)) return;
    void router.replace({ query: { ...route.query, openFile: sourceFile ?? undefined } });
  },
);

onBeforeUnmount(() => {
  window.removeEventListener("beforeunload", handleBeforeUnload);
});

function handleBeforeUnload(event: BeforeUnloadEvent) {
  if (store.isDirty) {
    event.preventDefault();
    event.returnValue = "";
  }
}

async function confirmDiscardChanges(): Promise<boolean> {
  if (!store.isDirty) return true;
  try {
    await ElMessageBox.confirm(t("nodeDesigner.unsavedBody"), t("nodeDesigner.unsavedTitle"), {
      confirmButtonText: t("nodeDesigner.leave"),
      cancelButtonText: t("nodeDesigner.stay"),
      type: "warning",
    });
    return true;
  } catch {
    return false;
  }
}

onBeforeRouteLeave(async () => await confirmDiscardChanges());

async function handleNew() {
  if (!(await confirmDiscardChanges())) return;
  store.newNode();
}

function openBrowser() {
  browser.openNodeBrowser();
}

async function handleViewCode() {
  try {
    previewedCode.value = await previewCode();
    showPreviewModal.value = true;
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string };
    ElMessage.error(
      t("nodeDesigner.renderFailed", {
        detail:
          translateServerMessage(err.response?.data?.detail ?? "") ||
          err.message ||
          t("common.unknownError"),
      }),
    );
  }
}

async function handleSave(): Promise<boolean> {
  saving.value = true;
  try {
    return await saveNode();
  } finally {
    saving.value = false;
  }
}

// Publish reads on-disk state, so unsaved Publishing-panel edits (version/tags)
// must be flushed first; abort if the save fails or is conflicted.
async function handlePublish() {
  if (!store.sourceFile && !store.designerState.node_name.trim()) {
    ElMessage.warning(t("nodeDesigner.saveFirst"));
    return;
  }
  if (!store.sourceFile || store.isDirty) {
    if (!(await handleSave())) return;
  }
  if (!store.sourceFile) return;
  publishFileName.value = store.sourceFile;
  showPublishModal.value = true;
}

async function handleEdit(fileName: string) {
  if (!(await confirmDiscardChanges())) return;
  try {
    await loadNodeForEdit(fileName);
    browser.closeNodeBrowser();
  } catch (e: unknown) {
    const err = e as { message?: string };
    ElMessage.error(
      t("nodeDesigner.openFailed", { detail: err.message || t("common.unknownError") }),
    );
  }
}

async function handleDuplicate(fileName: string) {
  if (!(await confirmDiscardChanges())) return;
  try {
    await duplicateNode(fileName);
    browser.closeNodeBrowser();
    ElMessage.info(t("nodeDesigner.duplicated"));
  } catch (e: unknown) {
    const err = e as { message?: string };
    ElMessage.error(
      t("nodeDesigner.duplicateFailed", {
        detail: err.message || t("common.unknownError"),
      }),
    );
  }
}

async function handleDelete(fileName: string) {
  try {
    await deleteCustomNode(fileName);
    if (store.sourceFile === fileName) store.newNode();
    await browser.fetchCustomNodes();
    ElMessage.success(t("nodeDesigner.deleted"));
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string };
    ElMessage.error(
      t("nodeDesigner.deleteFailed", {
        detail:
          translateServerMessage(err.response?.data?.detail ?? "") ||
          err.message ||
          t("common.unknownError"),
      }),
    );
  }
}
</script>

<style>
@import "./nodeDesigner/nodeDesigner.css";
</style>

<style scoped>
.node-designer-container {
  padding: 1rem;
  height: 100vh;
  max-height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-sizing: border-box;
}

.restore-banner {
  margin-bottom: 1rem;
  flex-shrink: 0;
}

.restore-banner :deep(.el-alert__title) {
  display: inline-flex;
  align-items: center;
  gap: 0.75rem;
}

.designer-layout {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 1rem;
  flex: 1;
  min-height: 0;
  height: 0;
  overflow: hidden;
}
</style>
