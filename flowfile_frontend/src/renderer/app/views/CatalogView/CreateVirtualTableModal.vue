<template>
  <div v-if="visible" class="modal-overlay" @click.self="$emit('close')">
    <div class="modal-card">
      <div class="modal-header">
        <h3>{{ t("vtModal.title") }}</h3>
        <button class="close-btn" @click="$emit('close')">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>
      <div class="modal-body">
        <div class="form-group">
          <label class="field-label">{{ t("catalogWriter.tableName") }}</label>
          <input v-model="name" class="input-field" :placeholder="t('catalogWriter.tableName')" />
          <p v-if="nameError" class="field-error">{{ nameError }}</p>
        </div>
        <div class="form-group">
          <label class="field-label">{{ t("common.description") }}</label>
          <input v-model="description" class="input-field" :placeholder="t('common.optional')" />
        </div>
        <div class="form-group">
          <label class="field-label">{{ t("createSync.catalogSchema") }}</label>
          <select v-model="selectedNamespaceId" class="input-field">
            <option v-for="ns in writableSchemaNamespaces" :key="ns.id" :value="ns.id">
              {{ ns.label }}
            </option>
          </select>
          <p v-if="writableSchemaNamespaces.length === 0" class="hint">
            {{ t("vtModal.noSchemas") }}
          </p>
        </div>
        <div class="form-group">
          <label class="field-label">{{ t("vtModal.producerFlow") }}</label>
          <select v-model="selectedFlowId" class="input-field">
            <option :value="null" disabled>{{ t("vtModal.selectFlow") }}</option>
            <option v-for="flow in flows" :key="flow.id" :value="flow.id">
              {{ flow.name }}
            </option>
          </select>
          <p v-if="flows.length === 0" class="hint">
            {{ t("vtModal.noFlows") }}
          </p>
        </div>

        <div class="virtual-info">
          <i class="fa-solid fa-bolt"></i>
          <span>{{ t("vtModal.info") }}</span>
        </div>

        <!-- Laziness blockers shown after creation -->
        <div v-if="createdTable?.laziness_blockers?.length" class="laziness-blockers">
          <div class="blockers-header">
            <i class="fa-solid fa-circle-info"></i>
            <span
              >{{ t("vtModal.notOptimizedBefore") }} <strong>{{ t("vtModal.notOptimized") }}</strong
              >{{ t("vtModal.notOptimizedAfter") }}</span
            >
          </div>
          <ul class="blocker-list">
            <li v-for="(reason, i) in createdTable.laziness_blockers" :key="i">{{ reason }}</li>
          </ul>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn-secondary" @click="$emit('close')">
          {{ createdTable ? t("labeling.done") : t("common.cancel") }}
        </button>
        <button
          v-if="!createdTable"
          class="btn-primary"
          :disabled="!canSubmit || submitting"
          @click="submit"
        >
          {{ submitting ? t("createSync.creating") : t("common.create") }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { CatalogApi } from "../../api/catalog.api";
import { useCatalogStore } from "../../stores/catalog-store";
import { validateCatalogName } from "../../composables/catalogNameValidation";
import { useWritableNamespaces } from "../../composables/useWritableNamespaces";
import { catalogSaveErrorMessage } from "../../composables/saveError";
import type { CatalogTable, FlowRegistration } from "../../types";
import { withoutHubRows } from "./hubRows";
import { useI18n } from "vue-i18n";

const { t } = useI18n();

const props = defineProps<{
  visible: boolean;
  namespaceId: number | null;
  defaultNamespaceId: number | null;
}>();

defineEmits(["close"]);

const catalogStore = useCatalogStore();
const name = ref("");
const description = ref("");
const selectedNamespaceId = ref<number | null>(null);
const selectedFlowId = ref<number | null>(null);
const submitting = ref(false);
const createdTable = ref<CatalogTable | null>(null);

const flows = computed((): FlowRegistration[] => withoutHubRows(catalogStore.allFlows));
const { writableSchemaNamespaces } = useWritableNamespaces();

const nameError = computed(() => validateCatalogName(name.value, "Table"));

const canSubmit = computed(() => {
  return name.value.trim() && !nameError.value && selectedFlowId.value !== null;
});

watch(
  () => props.visible,
  (val) => {
    if (val) {
      name.value = "";
      description.value = "";
      selectedNamespaceId.value = props.namespaceId;
      selectedFlowId.value = null;
      createdTable.value = null;
    }
  },
);

async function submit() {
  if (!canSubmit.value) return;
  submitting.value = true;
  try {
    const nsId = selectedNamespaceId.value ?? props.defaultNamespaceId;
    const result = await CatalogApi.createVirtualTable({
      name: name.value.trim(),
      namespace_id: nsId,
      description: description.value.trim() || null,
      producer_registration_id: selectedFlowId.value!,
    });
    createdTable.value = result;
    ElMessage.success(t("catalogToasts.virtualTableCreated"));
    await Promise.all([
      catalogStore.loadTree(),
      catalogStore.loadAllTables(),
      catalogStore.loadStats(),
    ]);
  } catch (e: any) {
    ElMessage.error(catalogSaveErrorMessage(e, "Failed to create virtual table"));
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-card {
  background: var(--color-background-primary);
  border-radius: var(--border-radius-lg);
  box-shadow: var(--shadow-lg);
  width: 480px;
  max-width: 90vw;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--spacing-4) var(--spacing-5);
  border-bottom: 1px solid var(--color-border-light);
  flex-shrink: 0;
}

.modal-header h3 {
  margin: 0;
  font-size: var(--font-size-lg);
}

.close-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  border-radius: var(--border-radius-sm);
  font-size: 14px;
}

.close-btn:hover {
  color: var(--color-text-primary);
  background: var(--color-background-hover);
}

.modal-body {
  padding: var(--spacing-4) var(--spacing-5);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-3);
  overflow-y: auto;
  max-height: 60vh;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-1);
}

.field-label {
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.input-field {
  width: 100%;
  padding: var(--spacing-2) var(--spacing-3);
  border: 1px solid var(--color-border-primary);
  border-radius: var(--border-radius-md);
  background: var(--color-background-primary);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  box-sizing: border-box;
}

.input-field:focus {
  outline: none;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.15);
}

.field-error {
  margin: 0;
  font-size: var(--font-size-xs);
  color: var(--el-color-danger);
}

select.input-field {
  appearance: auto;
}

.hint {
  margin: 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.virtual-info {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  background: rgba(59, 130, 246, 0.08);
  border: 1px solid rgba(59, 130, 246, 0.25);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-xs);
  color: var(--color-primary);
  line-height: 1.4;
}

.laziness-blockers {
  padding: 10px 12px;
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.3);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
}

.blockers-header {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-bottom: 6px;
  color: var(--color-warning);
}

.blocker-list {
  margin: 0;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.blocker-list li {
  font-family: var(--font-family-mono);
  font-size: var(--font-size-xs);
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: var(--spacing-2);
  padding: var(--spacing-3) var(--spacing-5);
  border-top: 1px solid var(--color-border-light);
  flex-shrink: 0;
}

.btn-primary {
  padding: var(--spacing-2) var(--spacing-4);
  background: var(--color-primary);
  color: #fff;
  border: none;
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-sm);
  cursor: pointer;
  transition: opacity var(--transition-fast);
}

.btn-primary:hover {
  opacity: 0.9;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-secondary {
  padding: var(--spacing-2) var(--spacing-4);
  background: var(--color-background-secondary);
  color: var(--color-text-secondary);
  border: 1px solid var(--color-border-primary);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-sm);
  cursor: pointer;
}

.btn-secondary:hover {
  background: var(--color-background-hover);
}
</style>
