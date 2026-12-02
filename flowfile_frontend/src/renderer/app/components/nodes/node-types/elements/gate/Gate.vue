<template>
  <div v-if="dataLoaded && nodeGate && gateInput" class="listbox-wrapper">
    <generic-node-settings
      v-model="nodeGate"
      @update:model-value="handleGenericSettingsUpdate"
      @request-save="saveSettings"
    >
      <div class="listbox-wrapper">
        <div class="listbox-subtitle">{{ t("nodeUi.gate.conditionSource") }}</div>
        <el-radio-group
          v-model="gateInput.condition_source"
          class="source-group"
          size="small"
          @change="handleConditionSourceChange"
        >
          <el-radio-button value="parameter">{{ t("nodeUi.gate.flowParameter") }}</el-radio-button>
          <el-radio-button value="formula">{{ t("nodeUi.gate.formula") }}</el-radio-button>
        </el-radio-group>

        <template v-if="gateInput.condition_source === 'parameter'">
          <div class="listbox-subtitle section-gap">{{ t("nodeUi.gate.condition") }}</div>
          <div v-if="parameters.length === 0" class="empty-state">
            <p class="empty-state-text">{{ t("nodeUi.gate.noParameters") }}</p>
            <el-button size="small" type="primary" @click="openFlowSettings">
              {{ t("nodeUi.gate.addParameter") }}
            </el-button>
          </div>
          <template v-else>
            <div class="condition-row">
              <div class="condition-field">
                <label class="field-label">{{ t("nodeUi.gate.parameter") }}</label>
                <el-select
                  v-model="gateInput.parameter"
                  size="small"
                  filterable
                  :placeholder="t('nodeUi.gate.selectParameter')"
                >
                  <el-option
                    v-for="parameter in parameters"
                    :key="parameter.name"
                    :label="parameter.name"
                    :value="parameter.name"
                  />
                </el-select>
              </div>
              <div class="condition-field">
                <label class="field-label">{{ t("nodeUi.gate.operator") }}</label>
                <el-select v-model="gateInput.operator" size="small">
                  <el-option
                    v-for="option in operatorOptions"
                    :key="option.value"
                    :label="option.label"
                    :value="option.value"
                  />
                </el-select>
              </div>
              <div v-if="showValueInput" class="condition-field">
                <label class="field-label">{{ t("nodeUi.gate.value") }}</label>
                <el-input v-model="gateInput.value" size="small" :placeholder="valuePlaceholder" />
              </div>
            </div>
            <div v-if="!gateInput.parameter" class="help-text">
              {{ t("nodeUi.gate.pickParameter") }}
            </div>
            <div v-else-if="parameterHint" class="help-text">{{ parameterHint }}</div>
            <div v-if="showListHint" class="help-text">{{ t("nodeUi.gate.commaValues") }}</div>
          </template>
          <div v-if="hasControlInput" class="help-text">
            {{ t("nodeUi.gate.controlOnlyFormula") }}
          </div>
        </template>

        <template v-else>
          <div class="listbox-subtitle section-gap">{{ t("nodeUi.gate.formula") }}</div>
          <div v-if="hasControlInput" class="source-banner">
            {{ t("nodeUi.gate.controlBanner") }}
          </div>
          <div v-else class="source-banner">{{ t("nodeUi.gate.dataBanner") }}</div>
          <main-editor-ref
            :key="String(nodeGate.node_id)"
            ref="editorChild"
            :editor-string="editorString"
            :input-source="
              gateInput.condition_source === 'formula' && hasControlInput ? 'right' : 'main'
            "
          />
          <div class="help-text">{{ t("nodeUi.gate.formulaHint") }}</div>
        </template>

        <div class="else-output-row">
          <el-switch
            v-model="elseOutputEnabled"
            size="small"
            :active-text="t('nodeUi.gate.elseOutput')"
            :inactive-text="t('nodeUi.gate.singleOutput')"
            @change="handleElseToggle"
          />
          <el-popover placement="top-start" :width="340" trigger="click">
            <template #reference>
              <span class="help-icon" role="button" :aria-label="t('nodeUi.gate.howRoutes')"
                >?</span
              >
            </template>
            <div class="gate-help">
              <p>{{ t("nodeUi.gate.routingHelp1") }}</p>
              <p>{{ t("nodeUi.gate.routingHelp2") }}</p>
            </div>
          </el-popover>
        </div>
        <div v-if="elseOutputEnabled" class="else-output-hint">{{ t("nodeUi.gate.elseHint") }}</div>
      </div>
    </generic-node-settings>
  </div>
</template>

<script lang="ts" setup>
import { computed, nextTick, ref } from "vue";
import { useI18n } from "vue-i18n";
import { ElMessageBox } from "element-plus";
import {
  GATE_OPERATOR_LABELS,
  GATE_OPERATORS_WITH_VALUE,
  type GateInput,
  type GateOperator,
  type NodeGate,
} from "@/types/node.types";
import { buildOutputHandles } from "@/utils/nodeHandles";
import type { FlowParameter } from "@/types/flow.types";
import type { NodeData } from "@/components/nodes/baseNode/nodeInterfaces";
import { useNodeStore } from "@/stores/node-store";
import { useFlowStore } from "@/stores/flow-store";
import { useEditorStore } from "@/stores/editor-store";
import { useNodeSettings } from "@/composables/useNodeSettings";
import GenericNodeSettings from "@/components/nodes/baseNode/genericNodeSettings.vue";
import MainEditorRef from "@/features/designer/editor/fullEditor.vue";

const nodeStore = useNodeStore();
const { t } = useI18n();
const flowStore = useFlowStore();
const editorStore = useEditorStore();
const dataLoaded = ref(false);
const nodeGate = ref<NodeGate | null>(null);
const nodeData = ref<NodeData | null>(null);
const gateInput = ref<GateInput | null>(null);
const editorString = ref("");
const editorChild = ref(null);
const elseOutputEnabled = ref(false);

// Shows the saved else output (on load and after a save), never an unsaved toggle.
const updateNodeOutputHandles = () => {
  const vfInstance = flowStore.vueFlowInstance;
  if (!vfInstance || !nodeGate.value) return;
  const vfNode = vfInstance.findNode(String(nodeGate.value.node_id));
  if (!vfNode) return;
  // Same derivation the canvas uses on flow open (NodeGate.output_names).
  vfNode.data.outputs = nodeGate.value.else_output
    ? buildOutputHandles(2, ["then", "else"])
    : buildOutputHandles(1);
};

// Fired only on user toggles (not on load), so drawer opens never prompt.
const handleElseToggle = async (enabled: boolean | string | number) => {
  if (enabled) return;
  const vfInstance = flowStore.vueFlowInstance;
  const nodeId = nodeGate.value?.node_id;
  if (!vfInstance || nodeId == null) return;
  const staleEdges = vfInstance.getEdges.value.filter(
    (edge: { source: string; sourceHandle?: string | null }) =>
      edge.source === String(nodeId) && edge.sourceHandle === "output-1",
  );
  if (staleEdges.length === 0) return;
  try {
    await ElMessageBox.confirm(
      t("nodeToasts.gateDeadEdgesBody", { n: staleEdges.length }),
      t("nodeToasts.gateDeadEdgesTitle"),
      {
        confirmButtonText:
          staleEdges.length === 1 ? t("nodeToasts.removeEdge") : t("nodeToasts.removeEdges"),
        cancelButtonText: t("compute.keep"),
        type: "warning",
      },
    );
  } catch {
    return;
  }
  // Turning the else output off and dropping its edges is one step.
  await saveSettingsDroppingEdges("Update gate settings", staleEdges);
};

const defaultGateInput = (): GateInput => ({
  condition_source: "parameter",
  parameter: "",
  operator: "equals",
  value: "",
  formula: "",
});

const operatorOptions = (Object.keys(GATE_OPERATOR_LABELS) as GateOperator[]).map((operator) => ({
  value: operator,
  label: t(`nodeUi.gate.operatorLabel.${operator}`),
}));

const parameters = computed<FlowParameter[]>(() => flowStore.parameters);

// Live canvas edges, not the one-time nodeData snapshot, so connecting or
// disconnecting the control pip while the drawer is open stays truthful.
const hasControlInput = computed(() => {
  const vfInstance = flowStore.vueFlowInstance;
  const nodeId = nodeGate.value?.node_id;
  if (vfInstance && nodeId != null) {
    return vfInstance.getEdges.value.some(
      (edge: { target: string; targetHandle?: string | null }) =>
        edge.target === String(nodeId) && edge.targetHandle === "input-1",
    );
  }
  return Boolean(nodeData.value?.right_input);
});

const openFlowSettings = () => editorStore.requestOpenFlowSettings();

// Leaving Formula unmounts the editor; capture its live buffer so flipping
// back remounts with the unsaved formula instead of the last-saved one.
const handleConditionSourceChange = (source: string | number | boolean | undefined) => {
  if (source !== "formula") {
    editorString.value = nodeStore.inputCode;
  }
};

const showValueInput = computed(() =>
  GATE_OPERATORS_WITH_VALUE.includes(gateInput.value?.operator ?? "equals"),
);

const showListHint = computed(
  () => gateInput.value?.operator === "in" || gateInput.value?.operator === "not_in",
);

const valuePlaceholder = computed(() =>
  showListHint.value ? t("nodeUi.gate.valueListPlaceholder") : t("nodeUi.gate.valuePlaceholder"),
);

const parameterHint = computed(() => {
  const selected = parameters.value.find((p) => p.name === gateInput.value?.parameter);
  if (!selected) return "";
  const type = selected.type ?? "string";
  return t("nodeUi.gate.parameterHint", {
    name: selected.name,
    type,
    value: selected.default_value || t("nodeUi.gate.emptyDefault"),
  });
});

const { saveSettings, saveSettingsDroppingEdges, pushNodeData, handleGenericSettingsUpdate } =
  useNodeSettings({
    nodeRef: nodeGate,
    onBeforeSave: () => {
      if (gateInput.value?.condition_source === "formula") {
        gateInput.value.formula = nodeStore.inputCode;
      }
      if (nodeGate.value) {
        nodeGate.value.else_output = elseOutputEnabled.value;
      }
    },
    onAfterSave: () => updateNodeOutputHandles(),
  });

const loadNodeData = async (nodeId: number) => {
  nodeData.value = await nodeStore.getNodeData(nodeId, false);
  nodeGate.value = (nodeData.value?.setting_input as NodeGate) ?? null;
  if (nodeGate.value) {
    if (!nodeGate.value.gate_input) {
      nodeGate.value.gate_input = defaultGateInput();
    }
    gateInput.value = nodeGate.value.gate_input;
    editorString.value = gateInput.value.formula ?? "";
    elseOutputEnabled.value = Boolean(nodeGate.value.else_output);
    dataLoaded.value = true;
  }
  // The drawer can open before the header has fetched flow settings, so make
  // sure the parameter dropdown has something to offer.
  if (flowStore.flowId > 0) await flowStore.loadParameters(flowStore.flowId);
  await nextTick();
  updateNodeOutputHandles();
};

defineExpose({ loadNodeData, pushNodeData, saveSettings });
</script>

<style scoped>
.source-group {
  margin-top: 4px;
}
.else-output-row {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.else-output-hint {
  margin-top: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.help-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--color-background-soft, #f0f0f0);
  color: var(--color-text-secondary, #777);
  font-size: 11px;
  font-weight: 600;
  cursor: help;
}
.gate-help p {
  margin: 0 0 8px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--color-text-secondary);
}
.gate-help p:last-child {
  margin-bottom: 0;
}
.section-gap {
  margin-top: 12px;
}
.condition-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: flex-end;
}
.condition-field {
  flex: 1;
  min-width: 150px;
  max-width: 250px;
}
.field-label {
  display: block;
  font-size: 12px;
  font-weight: 500;
  color: var(--color-text-secondary);
  margin-bottom: 4px;
}
.help-text {
  margin-top: 6px;
  font-size: 11px;
  color: var(--color-text-tertiary);
}
.source-banner {
  margin-bottom: 6px;
  padding: 6px 10px;
  font-size: 12px;
  color: var(--color-text-secondary);
  background: var(--color-background-muted);
  border-left: 3px solid var(--color-primary, #0891b2);
  border-radius: 4px;
}
.empty-state {
  padding: 10px 12px;
  border: 1px dashed var(--color-border, #dcdfe6);
  border-radius: 6px;
}
.empty-state-text {
  margin: 0 0 8px;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.4;
}
</style>
