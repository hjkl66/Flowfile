<template>
  <div v-if="dataLoaded && nodeWaitFor" class="listbox-wrapper">
    <generic-node-settings
      v-model="nodeWaitFor"
      @update:model-value="handleGenericSettingsUpdate"
      @request-save="saveSettings"
    >
      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.waitFor.title") }}</div>
        <p class="explainer">{{ t("nodeUi.waitFor.explainer1") }}</p>
        <p class="explainer">{{ t("nodeUi.waitFor.explainer2") }}</p>
      </div>
    </generic-node-settings>
  </div>
</template>

<script lang="ts" setup>
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import type { NodeMultiInput } from "../../../../../types/node.types";
import type { NodeData } from "../../../baseNode/nodeInterfaces";
import { useNodeStore } from "../../../../../stores/node-store";
import { useNodeSettings } from "../../../../../composables/useNodeSettings";
import GenericNodeSettings from "../../../baseNode/genericNodeSettings.vue";

const nodeStore = useNodeStore();
const { t } = useI18n();
const nodeWaitFor = ref<NodeMultiInput | null>(null);
const dataLoaded = ref(false);
const nodeData = ref<NodeData | null>(null);

const { saveSettings, pushNodeData, handleGenericSettingsUpdate } = useNodeSettings({
  nodeRef: nodeWaitFor,
});

const loadNodeData = async (nodeId: number) => {
  nodeData.value = await nodeStore.getNodeData(nodeId, false);
  nodeWaitFor.value = nodeData.value?.setting_input as NodeMultiInput;
  if (nodeWaitFor.value) {
    dataLoaded.value = true;
  }
};

defineExpose({ loadNodeData, pushNodeData, saveSettings });
</script>

<style scoped>
.explainer {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.4;
  margin: var(--spacing-2) 0;
}
</style>
