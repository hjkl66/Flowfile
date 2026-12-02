<template>
  <div v-if="dataLoaded && nodeFlowInput" class="flow-input-root">
    <generic-node-settings
      v-model="nodeFlowInput"
      @update:model-value="handleGenericSettingsUpdate"
      @request-save="saveSettings"
    >
      <p>
        {{ t("nodeUi.flowInput.description") }}
      </p>
      <div class="flow-input-field">
        <label class="flow-input-label">{{ t("nodeUi.flowInput.inputName") }}</label>
        <el-input
          v-model="nodeFlowInput.input_name"
          size="small"
          :placeholder="t('nodeUi.flowInput.inputNamePlaceholder')"
          @change="saveSettings"
        />
      </div>
      <div class="sample-section">
        <div class="sample-heading">{{ t("nodeUi.flowInput.sampleData") }}</div>
        <p class="sample-hint">
          {{ t("nodeUi.flowInput.sampleHint") }}
        </p>
        <raw-data-editor v-model="sampleData" />
      </div>
    </generic-node-settings>
  </div>
</template>

<script lang="ts" setup>
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import type { NodeData, NodeFlowInput, RawDataFormat } from "../../../../../types/node.types";
import { useNodeStore } from "../../../../../stores/node-store";
import { useNodeSettings } from "../../../../../composables/useNodeSettings";
import GenericNodeSettings from "../../../baseNode/genericNodeSettings.vue";
import RawDataEditor from "../manualInput/RawDataEditor.vue";

const nodeStore = useNodeStore();
const { t } = useI18n();
const dataLoaded = ref(false);
const nodeData = ref<null | NodeData>(null);
const nodeFlowInput = ref<NodeFlowInput | null>(null);
// v-model target for the shared editor; copied into the settings on save.
const sampleData = ref<RawDataFormat | null>(null);

const { saveSettings, pushNodeData, handleGenericSettingsUpdate } = useNodeSettings({
  nodeRef: nodeFlowInput,
  onBeforeSave: () => {
    if (nodeFlowInput.value && sampleData.value) {
      nodeFlowInput.value.raw_data_format = sampleData.value;
    }
    return true;
  },
});

const loadNodeData = async (nodeId: number) => {
  nodeData.value = await nodeStore.getNodeData(nodeId, false);
  nodeFlowInput.value = nodeData.value?.setting_input as NodeFlowInput;
  if (nodeFlowInput.value) {
    if (!nodeFlowInput.value.input_name) {
      nodeFlowInput.value.input_name = "input";
    }
    // The backend coerces a missing sample to empty columns/data; hand the
    // editor null in that case so it starts with its placeholder table.
    const rawDataFormat = nodeFlowInput.value.raw_data_format;
    sampleData.value =
      rawDataFormat && rawDataFormat.columns && rawDataFormat.columns.length > 0
        ? rawDataFormat
        : null;
    dataLoaded.value = true;
  }
};

defineExpose({
  loadNodeData,
  pushNodeData,
  saveSettings,
});
</script>

<style scoped>
.flow-input-root {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.flow-input-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 8px;
  margin-bottom: 12px;
}

.flow-input-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--color-text-secondary);
}

.sample-section {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.sample-heading {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.sample-hint {
  margin: 2px 0 4px 0;
  font-size: 12px;
  color: var(--color-text-muted);
}
</style>
