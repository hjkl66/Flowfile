<template>
  <div v-if="dataLoaded && nodeDataCleansing" class="listbox-wrapper">
    <generic-node-settings
      v-model="nodeDataCleansing"
      @update:model-value="handleGenericSettingsUpdate"
      @request-save="saveSettings"
    >
      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.dataCleansing.removeNulls") }}</div>
        <el-checkbox
          v-model="cleansingInput.remove_null_rows"
          :label="t('nodeUi.dataCleansing.removeNullRows')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.remove_null_columns"
          :label="t('nodeUi.dataCleansing.removeNullColumns')"
          size="small"
        />
        <div class="option-hint">{{ t("nodeUi.dataCleansing.nullHint") }}</div>
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.dataCleansing.columnsToCleanse") }}</div>
        <el-radio-group
          v-model="cleansingInput.selection_mode"
          class="mode-group"
          @change="onSelectionModeChange"
        >
          <el-radio label="all">{{ t("nodeUi.dataCleansing.allColumns") }}</el-radio>
          <el-radio label="list">{{ t("nodeUi.dataCleansing.selectedColumns") }}</el-radio>
        </el-radio-group>
        <div class="option-hint">{{ t("nodeUi.dataCleansing.scopeHint") }}</div>
      </div>

      <select-dynamic
        v-if="cleansingInput.selection_mode === 'list'"
        :select-inputs="selection"
        :show-keep-option="true"
        :show-data-type="false"
        :show-new-columns="false"
        :show-old-columns="true"
        :show-headers="true"
        :show-title="false"
        :title="t('nodeUi.select.title')"
        original-column-header="Column"
        @update-select-inputs="calculateSelects"
      />

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.dataCleansing.replaceNulls") }}</div>
        <el-checkbox
          v-model="cleansingInput.replace_nulls_with_blank"
          :label="t('nodeUi.dataCleansing.replaceNullsText')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.replace_nulls_with_zero"
          :label="t('nodeUi.dataCleansing.replaceNullsNumeric')"
          size="small"
        />
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.dataCleansing.removeChars") }}</div>
        <el-checkbox
          v-model="cleansingInput.trim_whitespace"
          :disabled="cleansingInput.remove_all_whitespace"
          :label="t('nodeUi.dataCleansing.trimWhitespace')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.normalize_whitespace"
          :disabled="cleansingInput.remove_all_whitespace"
          :label="t('nodeUi.dataCleansing.collapseWhitespace')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.remove_all_whitespace"
          :label="t('nodeUi.dataCleansing.allWhitespace')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.remove_letters"
          :label="t('nodeUi.dataCleansing.letters')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.remove_numbers"
          :label="t('nodeUi.dataCleansing.numbers')"
          size="small"
        />
        <el-checkbox
          v-model="cleansingInput.remove_punctuation"
          :label="t('nodeUi.dataCleansing.punctuation')"
          size="small"
        />
        <div class="option-hint">{{ t("nodeUi.dataCleansing.charsHint") }}</div>
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.dataCleansing.modifyCase") }}</div>
        <el-select v-model="cleansingInput.case_mode" size="small" style="width: 100%">
          <el-option
            v-for="option in caseOptions"
            :key="option.value"
            :label="t(`nodeUi.dataCleansing.case.${option.value}`)"
            :value="option.value"
          />
        </el-select>
      </div>
    </generic-node-settings>
  </div>
  <CodeLoader v-else />
</template>

<script lang="ts" setup>
import { ref, computed } from "vue";
import { useI18n } from "vue-i18n";
import { CodeLoader } from "vue-content-loader";
import type {
  CleansingCaseMode,
  DataCleansingInput,
  NodeDataCleansing,
  NodeData,
  SelectInput,
} from "@/types/node.types";
import { createSelectInputFromName } from "@/types/node.types";
import { useNodeStore } from "@/stores/node-store";
import { useNodeSettings } from "@/composables/useNodeSettings";
import selectDynamic from "@/components/nodes/baseNode/selectComponents/selectDynamic.vue";
import GenericNodeSettings from "@/components/nodes/baseNode/genericNodeSettings.vue";

const nodeStore = useNodeStore();
const { t } = useI18n();
const dataLoaded = ref(false);
const nodeDataCleansing = ref<null | NodeDataCleansing>(null);
const nodeData = ref<null | NodeData>(null);
const selection = ref<SelectInput[]>([]);

/** Mirrors DataCleansingInput's Pydantic defaults; a freshly dropped node arrives
 * as a NodePromise with no cleansing_input at all. */
const createDefaultCleansingInput = (): DataCleansingInput => ({
  remove_null_rows: false,
  remove_null_columns: false,
  selection_mode: "all",
  selected_columns: [],
  replace_nulls_with_blank: true,
  replace_nulls_with_zero: true,
  trim_whitespace: true,
  normalize_whitespace: false,
  remove_all_whitespace: false,
  remove_letters: false,
  remove_numbers: false,
  remove_punctuation: false,
  case_mode: "none",
});

const cleansingInput = ref<DataCleansingInput>(createDefaultCleansingInput());

const CASE_MODES: CleansingCaseMode[] = ["none", "uppercase", "lowercase", "titlecase"];
const caseOptions = computed(() =>
  CASE_MODES.map((value) => ({ value, label: t(`nodeUi.dataCleansing.case.${value}`) })),
);

const availableColumns = (): string[] => nodeData.value?.main_input?.columns ?? [];

const loadSelection = (columnsToKeep: string[]) => {
  selection.value = availableColumns().map((column) =>
    createSelectInputFromName(column, columnsToKeep.includes(column)),
  );
};

const setSelectedColumns = () => {
  cleansingInput.value.selected_columns = selection.value
    .filter((input) => input.keep)
    .map((input) => input.old_name);
};

const calculateSelects = (updatedInputs: SelectInput[]) => {
  selection.value = updatedInputs;
  setSelectedColumns();
};

// Switching to an empty list would silently cleanse nothing, so seed it with everything.
const onSelectionModeChange = () => {
  if (cleansingInput.value.selection_mode === "list" && selection.value.every((i) => !i.keep)) {
    loadSelection(availableColumns());
    setSelectedColumns();
  }
};

const { saveSettings, pushNodeData, handleGenericSettingsUpdate } = useNodeSettings({
  nodeRef: nodeDataCleansing,
  onBeforeSave: () => {
    if (!nodeDataCleansing.value) return false;
    if (cleansingInput.value.selection_mode === "list") {
      setSelectedColumns();
    }
    nodeDataCleansing.value.cleansing_input = cleansingInput.value;
    return true;
  },
});

const loadNodeData = async (nodeId: number) => {
  nodeData.value = await nodeStore.getNodeData(nodeId, false);
  nodeDataCleansing.value = nodeData.value?.setting_input;
  if (nodeDataCleansing.value) {
    if (nodeDataCleansing.value.cleansing_input) {
      cleansingInput.value = nodeDataCleansing.value.cleansing_input;
    } else {
      cleansingInput.value = createDefaultCleansingInput();
      nodeDataCleansing.value.cleansing_input = cleansingInput.value;
    }
    loadSelection(cleansingInput.value.selected_columns);
  }
  dataLoaded.value = true;
};

defineExpose({
  loadNodeData,
  pushNodeData,
  saveSettings,
});
</script>

<style scoped>
.mode-group {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
.option-hint {
  margin-top: 4px;
  font-size: 11px;
  color: #64748b;
}
</style>
