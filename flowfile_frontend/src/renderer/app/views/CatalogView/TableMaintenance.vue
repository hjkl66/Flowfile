<template>
  <span class="maintenance-actions">
    <button class="action-btn-lg" :disabled="!table.file_exists" @click="openOptimize">
      <i class="fa-solid fa-compress"></i>
      {{ t("tableMaint.optimize") }}
    </button>
    <button class="action-btn-lg" :disabled="!table.file_exists" @click="openVacuum">
      <i class="fa-solid fa-broom"></i>
      {{ t("tableMaint.vacuum") }}
    </button>
    <button
      v-if="canEnableTracking"
      class="action-btn-lg"
      :disabled="!table.file_exists || enablingCdc"
      :title="t('tableMaint.trackHint')"
      @click="enableTracking"
    >
      <i class="fa-solid fa-clock-rotate-left"></i>
      {{ t("cloudWriter.trackChanges") }}
    </button>

    <!-- Optimize dialog -->
    <el-dialog
      v-model="showOptimize"
      :title="t('tableMaint.optimizeTitle')"
      width="460px"
      append-to-body
    >
      <p class="dialog-help">
        {{ t("tableMaint.optimizeHint") }}
      </p>
      <div class="dialog-field">
        <label class="dialog-label">{{ t("tableMaint.zorder") }}</label>
        <el-select
          v-model="zOrderColumns"
          multiple
          filterable
          clearable
          size="small"
          :placeholder="t('tableMaint.compactOnly')"
        >
          <el-option v-for="col in columnNames" :key="col" :label="col" :value="col" />
        </el-select>
      </div>
      <div v-if="optimizeResult" class="dialog-result">
        <i class="fa-solid fa-circle-check"></i>
        Done. New size: {{ formatSize(optimizeResult.size_bytes) }}.
        <span v-if="optimizeFilesAdded !== null"> Files written: {{ optimizeFilesAdded }}.</span>
      </div>
      <template #footer>
        <el-button size="small" @click="showOptimize = false">{{ t("common.close") }}</el-button>
        <el-button size="small" type="primary" :loading="optimizing" @click="runOptimize">
          {{ t("tableMaint.runOptimize") }}
        </el-button>
      </template>
    </el-dialog>

    <!-- Vacuum dialog -->
    <el-dialog
      v-model="showVacuum"
      :title="t('tableMaint.vacuumTitle')"
      width="460px"
      append-to-body
    >
      <div class="dialog-warning">
        <i class="fa-solid fa-triangle-exclamation"></i>
        <span>
          {{ t("tableMaint.vacuumHint") }}
        </span>
      </div>
      <div class="dialog-field">
        <label class="dialog-label">{{ t("tableMaint.retention") }}</label>
        <el-input-number v-model="retentionHours" :min="0" :step="24" size="small" />
        <p v-if="retentionHours < 168" class="dialog-hint">
          {{ t("tableMaint.retentionWarn") }}
        </p>
      </div>
      <div class="dialog-field">
        <el-checkbox v-model="dryRun" size="small">
          {{ t("tableMaint.dryRun") }}
        </el-checkbox>
      </div>
      <div v-if="cursorsAtRisk" class="dialog-warning">
        <i class="fa-solid fa-triangle-exclamation"></i>
        <div class="dialog-warning-body">
          <span>
            {{
              cursorsAtRisk.message ??
              "Change-feed consumers still point at versions this vacuum would remove."
            }}
          </span>
          <ul class="at-risk-list">
            <li v-for="c in cursorsAtRisk.cursors ?? []" :key="c.consumer_key">
              {{ c.consumer_label ?? c.consumer_key }} — v{{ c.last_version }}
            </li>
          </ul>
          <el-button size="small" type="danger" :loading="vacuuming" @click="runVacuum(true)">
            {{ t("tableMaint.vacuumAnyway") }}
          </el-button>
        </div>
      </div>
      <div v-if="vacuumResult" class="dialog-result">
        <i class="fa-solid fa-circle-check"></i>
        {{ vacuumResult.dry_run ? "Would remove" : "Removed" }}
        {{ vacuumResult.file_count }} file{{ vacuumResult.file_count !== 1 ? "s" : "" }}.
        <span v-if="!vacuumResult.dry_run"
          >New size: {{ formatSize(vacuumResult.size_bytes) }}.</span
        >
      </div>
      <template #footer>
        <el-button size="small" @click="showVacuum = false">{{ t("common.close") }}</el-button>
        <el-button
          size="small"
          :type="dryRun ? 'primary' : 'danger'"
          :loading="vacuuming"
          @click="runVacuum()"
        >
          {{ dryRun ? "Run dry run" : "Run vacuum" }}
        </el-button>
      </template>
    </el-dialog>
  </span>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import type {
  CatalogTable,
  CdcCursorsAtRiskDetail,
  OptimizeTableResponse,
  VacuumTableResponse,
} from "../../types";
import { useCatalogStore } from "../../stores/catalog-store";
import { useResourceSharing } from "../../composables/useResourceSharing";
import { formatSize } from "./catalog-formatters";
import { useI18n } from "vue-i18n";
import { translateServerMessage } from "@/i18n/serverMessages";

const { t } = useI18n();

const props = defineProps<{ table: CatalogTable }>();
const store = useCatalogStore();
const { canManage } = useResourceSharing();

const columnNames = computed(() => props.table.schema_columns.map((c) => c.name));

const showOptimize = ref(false);
const zOrderColumns = ref<string[]>([]);
const optimizing = ref(false);
const optimizeResult = ref<OptimizeTableResponse | null>(null);

const optimizeFilesAdded = computed(() => {
  const m = optimizeResult.value?.metrics as Record<string, unknown> | undefined;
  const v = m?.numFilesAdded ?? m?.num_files_added;
  return typeof v === "number" ? v : null;
});

function openOptimize() {
  optimizeResult.value = null;
  zOrderColumns.value = [];
  showOptimize.value = true;
}

async function runOptimize() {
  optimizing.value = true;
  try {
    optimizeResult.value = await store.optimizeTable(
      props.table.id,
      zOrderColumns.value.length ? zOrderColumns.value : null,
    );
    ElMessage.success(t("catalogToasts.tableOptimized"));
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail ?? e?.message ?? "Optimize failed");
  } finally {
    optimizing.value = false;
  }
}

const showVacuum = ref(false);
const retentionHours = ref(168);
const dryRun = ref(true);
const vacuuming = ref(false);
const vacuumResult = ref<VacuumTableResponse | null>(null);

const cursorsAtRisk = ref<CdcCursorsAtRiskDetail | null>(null);

function openVacuum() {
  vacuumResult.value = null;
  cursorsAtRisk.value = null;
  retentionHours.value = 168;
  dryRun.value = true;
  showVacuum.value = true;
}

async function runVacuum(force = false) {
  vacuuming.value = true;
  cursorsAtRisk.value = null;
  try {
    vacuumResult.value = await store.vacuumTable(
      props.table.id,
      retentionHours.value,
      dryRun.value,
      force,
    );
    ElMessage.success(dryRun.value ? "Dry run complete" : "Table vacuumed");
  } catch (e: any) {
    const detail = e?.response?.data?.detail;
    if (e?.response?.status === 409 && detail?.error_code === "CDC_CURSORS_AT_RISK") {
      cursorsAtRisk.value = detail;
    } else {
      ElMessage.error(detail ?? e?.message ?? "Vacuum failed");
    }
  } finally {
    vacuuming.value = false;
  }
}

// Enable-only (the Delta property never comes back off), so this is a button, not a toggle.
const enablingCdc = ref(false);

const canEnableTracking = computed(
  () =>
    !props.table.cdc_enabled &&
    props.table.table_type !== "virtual" &&
    !props.table.scd2 &&
    canManage(props.table),
);

async function enableTracking() {
  try {
    await ElMessageBox.confirm(
      t("catalogToasts.trackChangesBody"),
      t("catalogToasts.trackChangesTitle"),
      {
        confirmButtonText: t("catalogToasts.enable"),
        cancelButtonText: t("common.cancel"),
        type: "warning",
      },
    );
  } catch {
    return;
  }
  enablingCdc.value = true;
  try {
    await store.enableTableCdc(props.table.id);
    ElMessage.success(t("nodeToasts.cdcEnabled"));
  } catch (e: any) {
    ElMessage.error(
      translateServerMessage(e?.response?.data?.detail ?? "") ||
        e?.message ||
        t("nodeToasts.cdcEnableFailed"),
    );
  } finally {
    enablingCdc.value = false;
  }
}
</script>

<style scoped>
.maintenance-actions {
  display: contents;
}

/* Match TableDetailPanel's .action-btn-lg (scoped CSS there doesn't reach this child). */
.action-btn-lg {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  padding: var(--spacing-1) var(--spacing-3);
  background: transparent;
  color: var(--color-text-secondary);
  border: 1px solid var(--color-border-primary);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-xs);
  cursor: pointer;
  transition: all var(--transition-fast);
}
.action-btn-lg:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}
.action-btn-lg:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.dialog-help {
  margin: 0 0 12px;
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.4;
}

.dialog-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 12px;
}

.dialog-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--color-text-secondary);
}

.dialog-hint {
  margin: 0;
  font-size: 11px;
  color: var(--color-text-tertiary);
}

.dialog-warning {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  margin-bottom: 12px;
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.3);
  border-radius: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.4;
}

.dialog-warning i {
  color: var(--color-warning, #f59e0b);
  margin-top: 2px;
}

.dialog-warning-body {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
}

.at-risk-list {
  margin: 0;
  padding-left: 16px;
}

.dialog-result {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--color-success, #22c55e);
  margin-top: 4px;
}
</style>
