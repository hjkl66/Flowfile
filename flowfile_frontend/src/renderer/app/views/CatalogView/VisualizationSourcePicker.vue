<template>
  <el-dialog
    v-model="open"
    :title="t('vizSource.newChart')"
    width="520px"
    append-to-body
    destroy-on-close
    :close-on-click-modal="false"
  >
    <div class="picker-body">
      <el-radio-group v-model="mode" size="default" class="picker-mode">
        <el-radio-button value="table">{{ t("vizSource.fromTable") }}</el-radio-button>
        <el-radio-button value="sql">{{ t("vizSource.fromSql") }}</el-radio-button>
      </el-radio-group>

      <div v-if="mode === 'table'" class="picker-section">
        <label class="picker-label">{{ t("vizSource.catalogBreadcrumb") }}</label>
        <el-cascader
          v-model="selectedTablePath"
          :options="offeredOptions"
          :props="cascaderProps"
          :disabled="loadingTree"
          :placeholder="t('vizSource.selectTable')"
          filterable
          clearable
          class="picker-cascader"
          @visible-change="dropdownOpen = $event"
        />
        <p v-if="loadingTree" class="picker-hint">{{ t("vizSource.loadingCatalog") }}</p>
        <p v-else-if="!tableOptions.length" class="picker-hint">
          {{ t("vizSource.noTables") }}
        </p>
        <p v-else class="picker-hint">
          {{ t("vizSource.tableHint") }}
        </p>
      </div>

      <div v-else class="picker-section">
        <label class="picker-label">{{ t("vizSource.sqlQuery") }}</label>
        <el-input
          v-model="sql"
          type="textarea"
          :rows="6"
          :placeholder="t('vizSource.sqlPlaceholder')"
          class="picker-sql"
        />
        <p class="picker-hint">
          {{ t("vizSource.sqlHint") }}
        </p>
      </div>
    </div>

    <template #footer>
      <el-button @click="open = false">{{ t("common.cancel") }}</el-button>
      <el-button type="primary" :disabled="!canContinue" @click="onContinue">
        {{ t("common.next") }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";
import { computed, ref, shallowRef, watch } from "vue";
import { useCatalogStore } from "../../stores/catalog-store";
import type { NamespaceTree, VizSourceDescriptor } from "../../types";
import { pickableCatalogs, pickedSource, type SavedIn } from "./chartSaveTarget";

const { t } = useI18n();

const props = defineProps<{
  modelValue: boolean;
  /** Set for a chart made inside a dashboard: the catalog that dashboard, and so the chart, is saved in. */
  savedIn?: SavedIn;
}>();
const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "picked", source: VizSourceDescriptor): void;
}>();

const open = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const store = useCatalogStore();

type Mode = "table" | "sql";
const mode = ref<Mode>("table");
const selectedTablePath = ref<string[] | null>(null);
const sql = ref("");

interface CascadeOption {
  value: string;
  label: string;
  children?: CascadeOption[];
  disabled?: boolean;
}

// Tag cascader values with `ns:` / `tbl:` prefixes so namespace and table ids
// can never collide regardless of how the backend numbers them — and so a
// theoretical id of 0 still parses correctly. Combined with checkStrictly:false
// the cascader only commits to a leaf (an actual table).
const NS_PREFIX = "ns:";
const TBL_PREFIX = "tbl:";

const toCascade = (node: NamespaceTree): CascadeOption => {
  const childNs = node.children.map(toCascade);
  const tableLeaves: CascadeOption[] = node.tables.map((t) => ({
    value: `${TBL_PREFIX}${t.id}`,
    label: t.name,
  }));
  const children = [...childNs, ...tableLeaves];
  return {
    value: `${NS_PREFIX}${node.id}`,
    label: node.name,
    children: children.length ? children : undefined,
    disabled: !children.length,
  };
};

const tableOptions = computed<CascadeOption[]>(() =>
  pickableCatalogs(store.tree, props.savedIn).map(toCascade),
);

const dropdownOpen = ref(false);

/**
 * The tables the field lists. The cascader keeps its search results when its options are replaced,
 * and a result of the replaced list picks nothing, so a tree read again while the dropdown is open
 * is shown once it closes: after the flush, or the reset would undo the pick that closed it. An
 * empty list has nothing to lose and is replaced at once.
 */
const offeredOptions = shallowRef<CascadeOption[]>([]);
watch(
  [tableOptions, dropdownOpen],
  () => {
    if (!dropdownOpen.value || !offeredOptions.value.length) {
      offeredOptions.value = tableOptions.value;
    }
  },
  { immediate: true, flush: "post" },
);

// Tracks the in-flight loadTree() triggered when the dialog opens; goes back
// to false on success or failure so the empty-state hint can render.
const loadingTree = ref(false);

const cascaderProps = {
  checkStrictly: false,
  expandTrigger: "hover" as const,
};

watch(open, async (v) => {
  if (!v) return;
  // Reset state every time the dialog opens.
  mode.value = "table";
  selectedTablePath.value = null;
  sql.value = "";
  dropdownOpen.value = false;
  if (store.tree.length) return;
  loadingTree.value = true;
  try {
    await store.loadTree();
  } catch (err) {
    console.warn("[catalog] tree refresh failed", err);
  } finally {
    loadingTree.value = false;
  }
});

const parseTableLeaf = (path: string[] | null): number | null => {
  const last = path?.[path.length - 1];
  if (typeof last !== "string" || !last.startsWith(TBL_PREFIX)) return null;
  const id = Number(last.slice(TBL_PREFIX.length));
  return Number.isFinite(id) ? id : null;
};

const canContinue = computed(() => {
  if (mode.value === "table") {
    return parseTableLeaf(selectedTablePath.value) !== null;
  }
  return sql.value.trim().length > 0;
});

const onContinue = () => {
  if (mode.value === "table") {
    const tableId = parseTableLeaf(selectedTablePath.value);
    if (tableId === null) return;
    const table = store.findTableInTree(tableId);
    emit(
      "picked",
      table ? pickedSource(table, props.savedIn) : { source_type: "table", table_id: tableId },
    );
  } else {
    const trimmed = sql.value.trim();
    if (!trimmed) return;
    emit("picked", { source_type: "sql", sql_query: trimmed });
  }
  open.value = false;
};
</script>

<style scoped>
.picker-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.picker-mode {
  align-self: flex-start;
}
.picker-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.picker-label {
  font-size: 12px;
  color: var(--el-text-color-regular);
}
.picker-cascader {
  width: 100%;
}
.picker-sql :deep(.el-textarea__inner) {
  font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
  font-size: 12.5px;
}
.picker-hint {
  margin: 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
</style>
