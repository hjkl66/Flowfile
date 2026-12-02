<template>
  <div v-if="dataLoaded && nodeListFiles" class="listbox-wrapper">
    <generic-node-settings
      v-model="nodeListFiles"
      @update:model-value="handleGenericSettingsUpdate"
      @request-save="saveSettings"
    >
      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.listFiles.folder") }}</div>
        <FilePathInput
          v-model="nodeListFiles.path"
          mode="open"
          allow-directory-selection
          :dialog-title="t('nodeUi.listFiles.dialogTitle')"
          :placeholder="t('nodeUi.listFiles.pathPlaceholder')"
          @update:model-value="saveSettings"
        />
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.listFiles.filter") }}</div>
        <el-row align="middle" class="setting-row">
          <el-col :span="10" class="grid-content">{{ t("nodeUi.listFiles.fileTypes") }}</el-col>
          <el-col :span="14">
            <el-select
              v-model="nodeListFiles.file_types"
              multiple
              filterable
              allow-create
              default-first-option
              size="small"
              class="full-width"
              :placeholder="t('nodeUi.listFiles.allTypes')"
              @change="saveSettings"
            >
              <el-option v-for="t in commonFileTypes" :key="t" :label="t" :value="t" />
            </el-select>
          </el-col>
        </el-row>
        <div class="hint">{{ t("nodeUi.listFiles.fileTypesHint") }}</div>

        <el-row align="middle" class="setting-row">
          <el-col :span="10" class="grid-content">{{ t("nodeUi.listFiles.include") }}</el-col>
          <el-col :span="14">
            <el-checkbox
              v-model="nodeListFiles.include_files"
              :label="t('nodeUi.listFiles.files')"
              size="small"
              @change="saveSettings"
            />
            <el-checkbox
              v-model="nodeListFiles.include_directories"
              :label="t('nodeUi.listFiles.folders')"
              size="small"
              @change="saveSettings"
            />
          </el-col>
        </el-row>
        <el-row align="middle" class="setting-row">
          <el-col :span="10" class="grid-content">{{ t("nodeUi.listFiles.hiddenFiles") }}</el-col>
          <el-col :span="14">
            <el-switch v-model="nodeListFiles.include_hidden" size="small" @change="saveSettings" />
          </el-col>
        </el-row>
      </div>

      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.listFiles.subfolders") }}</div>
        <el-row align="middle" class="setting-row">
          <el-col :span="10" class="grid-content">{{
            t("nodeUi.listFiles.searchSubfolders")
          }}</el-col>
          <el-col :span="14">
            <el-switch v-model="nodeListFiles.recursive" size="small" @change="saveSettings" />
          </el-col>
        </el-row>
        <el-row v-if="nodeListFiles.recursive" align="middle" class="setting-row">
          <el-col :span="10" class="grid-content">{{ t("nodeUi.listFiles.maxDepth") }}</el-col>
          <el-col :span="8">
            <el-input
              v-model.number="nodeListFiles.max_depth"
              size="small"
              type="number"
              :min="1"
              :max="50"
              @change="saveSettings"
            />
          </el-col>
        </el-row>
        <el-row align="middle" class="setting-row">
          <el-col :span="10" class="grid-content">{{ t("nodeUi.listFiles.maxRows") }}</el-col>
          <el-col :span="8">
            <el-input
              v-model.number="maxFilesInput"
              size="small"
              type="number"
              :min="1"
              :placeholder="t('nodeUi.listFiles.noLimit')"
              @change="saveSettings"
            />
          </el-col>
        </el-row>
      </div>
    </generic-node-settings>
  </div>
  <code-loader v-else />
</template>

<script lang="ts" setup>
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import { CodeLoader } from "vue-content-loader";
import { ElMessage } from "element-plus";
import type { NodeListFiles } from "@/types/node.types";
import type { NodeData } from "@/components/nodes/baseNode/nodeInterfaces";
import { useNodeStore } from "@/stores/node-store";
import { useNodeSettings } from "@/composables/useNodeSettings";
import GenericNodeSettings from "@/components/nodes/baseNode/genericNodeSettings.vue";
import FilePathInput from "@/components/common/FileBrowser/FilePathInput.vue";

const nodeStore = useNodeStore();
const { t } = useI18n();
const dataLoaded = ref(false);
const nodeListFiles = ref<null | NodeListFiles>(null);
const nodeData = ref<null | NodeData>(null);
const maxFilesInput = ref<number | null>(null);

const commonFileTypes = ["csv", "parquet", "xlsx", "json", "ndjson", "txt", "ipc", "avro"];

const { saveSettings, pushNodeData, handleGenericSettingsUpdate } = useNodeSettings({
  nodeRef: nodeListFiles,
  onBeforeSave: () => {
    if (!nodeListFiles.value) return false;
    if (!nodeListFiles.value.include_files && !nodeListFiles.value.include_directories) {
      ElMessage.error(t("nodeToasts.selectFilesOrFolders"));
      return false;
    }
    const n = Number(maxFilesInput.value);
    nodeListFiles.value.max_files = Number.isFinite(n) && n >= 1 ? n : null;
    return true;
  },
});

const defaults = (): Partial<NodeListFiles> => ({
  path: "",
  file_types: [],
  recursive: false,
  max_depth: 5,
  include_hidden: false,
  include_files: true,
  include_directories: false,
  max_files: null,
});

const loadNodeData = async (nodeId: number) => {
  nodeData.value = await nodeStore.getNodeData(nodeId, false);
  nodeListFiles.value = nodeData.value?.setting_input;
  if (nodeListFiles.value) {
    if (!nodeListFiles.value.is_setup) {
      Object.assign(nodeListFiles.value, defaults());
    }
    nodeListFiles.value.file_types = nodeListFiles.value.file_types ?? [];
    maxFilesInput.value = nodeListFiles.value.max_files ?? null;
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
.setting-row {
  margin-top: 6px;
}
.full-width {
  width: 100%;
}
.hint {
  margin-top: 4px;
  font-size: 11px;
  color: #64748b;
}
</style>
