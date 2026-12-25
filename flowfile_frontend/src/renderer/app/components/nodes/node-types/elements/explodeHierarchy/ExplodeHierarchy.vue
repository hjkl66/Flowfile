<template>
  <div v-if="dataLoaded && nodeExplodeHierarchy" class="listbox-wrapper">
    <generic-node-settings
      v-model="nodeExplodeHierarchy"
      @update:model-value="handleGenericSettingsUpdate"
      @request-save="saveSettings"
    >
      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("explodeHierarchy.hierarchy") }}</div>
        <div class="field">
          <label class="field-label" for="explode-hierarchy-parent">{{
            t("explodeHierarchy.parentColumn")
          }}</label>
          <el-select
            id="explode-hierarchy-parent"
            v-model="settings.parent_column"
            filterable
            :placeholder="t('explodeHierarchy.selectColumn')"
            size="small"
            class="full-width"
          >
            <el-option
              v-for="col in incomingColumns"
              :key="col.name"
              :label="col.name"
              :value="col.name"
            >
              <span>{{ col.name }}</span>
              <span class="column-type">{{ describeDataType(col.data_type) }}</span>
            </el-option>
          </el-select>
          <div class="hint">{{ t("explodeHierarchy.parentHint") }}</div>
        </div>

        <div class="field">
          <label class="field-label" for="explode-hierarchy-child">{{
            t("explodeHierarchy.childColumn")
          }}</label>
          <el-select
            id="explode-hierarchy-child"
            v-model="settings.child_column"
            filterable
            :placeholder="t('explodeHierarchy.selectColumn')"
            size="small"
            class="full-width"
          >
            <el-option
              v-for="col in incomingColumns"
              :key="col.name"
              :label="col.name"
              :value="col.name"
            >
              <span>{{ col.name }}</span>
              <span class="column-type">{{ describeDataType(col.data_type) }}</span>
            </el-option>
          </el-select>
          <div class="hint">{{ t("explodeHierarchy.childHint") }}</div>
          <div v-if="sameParentAndChild" class="field-warning">
            {{ t("explodeHierarchy.sameColumnWarning") }}
          </div>
        </div>

        <div class="field">
          <label class="field-label" for="explode-hierarchy-quantity">
            {{ t("explodeHierarchy.quantityColumn") }}
            <span class="field-optional">{{ t("common.optional") }}</span>
          </label>
          <el-select
            id="explode-hierarchy-quantity"
            v-model="settings.quantity_column"
            filterable
            clearable
            :placeholder="t('explodeHierarchy.quantityPlaceholder')"
            size="small"
            class="full-width"
          >
            <el-option
              v-for="col in incomingColumns"
              :key="col.name"
              :label="col.name"
              :value="col.name"
            >
              <span>{{ col.name }}</span>
              <span class="column-type">{{ describeDataType(col.data_type) }}</span>
            </el-option>
          </el-select>
          <div class="hint">{{ t("explodeHierarchy.quantityHint") }}</div>
        </div>
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("explodeHierarchy.output") }}</div>
        <div class="field">
          <el-radio-group v-model="settings.output_detail" size="small">
            <el-radio-button
              v-for="option in HIERARCHY_OUTPUT_OPTIONS"
              :key="option.value"
              :value="option.value"
            >
              {{ t(`explodeHierarchy.o_${option.value}`) }}
            </el-radio-button>
          </el-radio-group>
          <div class="hint output-description">
            {{ t(`explodeHierarchy.d_${selectedOutput.value}`) }}
          </div>
          <ul class="output-columns" :aria-label="t('explodeHierarchy.outputColumns')">
            <li v-for="col in outputColumns" :key="col.name" class="output-column">
              <code>{{ col.name }}</code>
              <span class="output-column-description">{{
                t(`explodeHierarchy.c_${selectedOutput.value}_${col.name}`)
              }}</span>
            </li>
          </ul>
        </div>
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("explodeHierarchy.options") }}</div>
        <div class="field">
          <div class="switch-row">
            <span class="field-label">{{ t("explodeHierarchy.topLevelOnly") }}</span>
            <el-switch v-model="settings.top_level_only" size="small" />
          </div>
          <div class="hint">{{ t("explodeHierarchy.topLevelOnlyHint") }}</div>
        </div>

        <div class="field">
          <div class="switch-row">
            <span class="field-label">{{ t("explodeHierarchy.includeSelf") }}</span>
            <el-switch v-model="settings.include_self" size="small" />
          </div>
          <div class="hint">{{ t("explodeHierarchy.includeSelfHint") }}</div>
        </div>

        <div class="field">
          <label class="field-label" for="explode-hierarchy-max-depth">
            {{ t("explodeHierarchy.maxDepth") }}
            <span class="field-optional">{{ t("common.optional") }}</span>
          </label>
          <el-input-number
            id="explode-hierarchy-max-depth"
            v-model="settings.max_depth"
            :min="0"
            :max="MAX_HIERARCHY_DEPTH"
            :precision="0"
            :step="1"
            size="small"
            controls-position="right"
            :placeholder="t('explodeHierarchy.unlimited')"
          />
          <div class="hint">{{ t("explodeHierarchy.maxDepthHint") }}</div>
        </div>
      </div>

      <div class="info-banner">
        {{ t("explodeHierarchy.bannerBefore") }}
        <code>ancestor</code> {{ t("explodeHierarchy.bannerOr") }} <code>descendant</code>
        {{ t("explodeHierarchy.bannerAfter") }}
      </div>
    </generic-node-settings>
  </div>
  <CodeLoader v-else />
</template>

<script lang="ts" setup>
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { ElMessage } from "element-plus";
import { CodeLoader } from "vue-content-loader";
import { useNodeStore } from "../../../../../stores/node-store";
import { useNodeSettings } from "../../../../../composables/useNodeSettings";
import GenericNodeSettings from "../../../baseNode/genericNodeSettings.vue";
import type {
  ExplodeHierarchyInput,
  NodeData,
  NodeExplodeHierarchy,
} from "../../../../../types/node.types";
import {
  HIERARCHY_OUTPUT_OPTIONS,
  MAX_HIERARCHY_DEPTH,
  createExplodeHierarchyInput,
  createExplodeHierarchyNode,
  explodeHierarchyConfigError,
  hierarchyOutputColumns,
  hierarchyOutputOption,
  normalizeExplodeHierarchyInput,
} from "./explodeHierarchy";
import { describeDataType } from "../../../../../utils/geometry";

const { t } = useI18n();
const nodeStore = useNodeStore();
const dataLoaded = ref(false);
const nodeExplodeHierarchy = ref<NodeExplodeHierarchy | null>(null);
const nodeData = ref<NodeData | null>(null);

const settings = computed<ExplodeHierarchyInput>(
  () => nodeExplodeHierarchy.value?.explode_hierarchy_input ?? createExplodeHierarchyInput(),
);

const incomingColumns = computed(() => {
  const mainInput = nodeData.value?.main_input;
  if (mainInput?.table_schema?.length) return mainInput.table_schema;
  return (mainInput?.columns ?? []).map((name) => ({ name, data_type: "" }));
});

const sameParentAndChild = computed(
  () =>
    !!settings.value.parent_column && settings.value.parent_column === settings.value.child_column,
);

const selectedOutput = computed(() => hierarchyOutputOption(settings.value.output_detail));
const outputColumns = computed(() => hierarchyOutputColumns(settings.value.output_detail));

const { saveSettings, pushNodeData, handleGenericSettingsUpdate } = useNodeSettings({
  nodeRef: nodeExplodeHierarchy,
  onBeforeSave: () => {
    if (!nodeExplodeHierarchy.value) return false;
    const input = normalizeExplodeHierarchyInput(
      nodeExplodeHierarchy.value.explode_hierarchy_input,
    );
    nodeExplodeHierarchy.value.explode_hierarchy_input = input;
    const error = explodeHierarchyConfigError(input);
    if (!error) return true;
    ElMessage.warning({ message: error, showClose: true });
    return false;
  },
});

const loadNodeData = async (nodeId: number) => {
  nodeData.value = await nodeStore.getNodeData(nodeId, false);
  if (nodeData.value?.setting_input?.is_setup) {
    nodeExplodeHierarchy.value = nodeData.value.setting_input as NodeExplodeHierarchy;
    nodeExplodeHierarchy.value.explode_hierarchy_input = normalizeExplodeHierarchyInput(
      nodeExplodeHierarchy.value.explode_hierarchy_input,
    );
  } else {
    nodeExplodeHierarchy.value = createExplodeHierarchyNode(
      Number(nodeStore.flow_id),
      Number(nodeStore.node_id ?? nodeId),
    );
    nodeExplodeHierarchy.value.depending_on_id = nodeData.value?.main_input?.node_id;
  }
  dataLoaded.value = true;
};

defineExpose({ loadNodeData, pushNodeData, saveSettings });
</script>

<style scoped>
.field {
  padding: var(--spacing-2) var(--spacing-2) 0;
}

.field:last-child {
  padding-bottom: var(--spacing-2);
}

.field-label {
  display: block;
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
  margin-bottom: var(--spacing-1);
}

.field-optional {
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  margin-left: 4px;
}

.full-width {
  width: 100%;
}

.hint {
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
  line-height: 1.4;
  margin-top: 4px;
}

.field-warning {
  margin-top: 6px;
  color: var(--color-danger);
  font-size: var(--font-size-xs);
  padding: 4px 8px;
  background: var(--color-danger-light);
  border-radius: 3px;
}

.column-type {
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
  margin-left: 8px;
}

.switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-2);
}

.switch-row .field-label {
  margin-bottom: 0;
}

.output-description {
  margin-top: var(--spacing-2);
}

.output-columns {
  list-style: none;
  margin: var(--spacing-2) 0 0;
  padding: 4px 0;
  border: 1px solid var(--color-border-light);
  border-radius: 3px;
}

.output-column {
  display: grid;
  grid-template-columns: 96px 1fr;
  align-items: baseline;
  gap: 8px;
  padding: 2px 8px;
  font-size: var(--font-size-xs);
}

.output-column-description {
  color: var(--color-text-secondary);
}

.info-banner {
  margin: var(--spacing-3) var(--spacing-1) 0;
  padding: var(--spacing-2) var(--spacing-3);
  background-color: var(--color-info-light);
  border-left: 3px solid var(--color-info, #1890ff);
  font-size: var(--font-size-sm);
  color: var(--color-text-primary);
}

code {
  background: var(--color-background-secondary, #f5f5f5);
  padding: 0 4px;
  border-radius: 3px;
  font-size: 0.9em;
}
</style>
