<template>
  <div class="i18n-view">
    <header class="i18n-head">
      <div>
        <h1>{{ t("i18nManager.title") }}</h1>
        <p class="i18n-sub">{{ t("i18nManager.intro") }}</p>
      </div>
      <div class="i18n-head-actions">
        <el-button size="small" @click="copyMissing">{{ t("i18nManager.copyMissing") }}</el-button>
        <el-button size="small" type="primary" :disabled="!editedCount" @click="downloadPatch">
          {{ t("i18nManager.exportPatch") }}
        </el-button>
        <el-button size="small" type="danger" plain :disabled="!editedCount" @click="clearEdits">
          {{ t("i18nManager.clearEdits") }}
        </el-button>
      </div>
    </header>

    <section class="i18n-stats">
      <div class="stat">
        <span class="stat-value">{{ stats.total }}</span>
        <span class="stat-label">{{ t("i18nManager.statTotal") }}</span>
      </div>
      <div class="stat">
        <span class="stat-value ok">{{ stats.translated }}</span>
        <span class="stat-label">{{ t("i18nManager.statTranslated") }}</span>
      </div>
      <div class="stat">
        <span class="stat-value warn">{{ stats.missing }}</span>
        <span class="stat-label">{{ t("i18nManager.statMissing") }}</span>
      </div>
      <div class="stat">
        <span class="stat-value muted">{{ stats.onlyZh }}</span>
        <span class="stat-label">{{ t("i18nManager.statOnlyZh") }}</span>
      </div>
      <div class="stat">
        <span class="stat-value muted">{{ stats.unused }}</span>
        <span class="stat-label">{{ t("i18nManager.statUnused") }}</span>
      </div>
      <div class="stat">
        <span class="stat-value edit">{{ editedCount }}</span>
        <span class="stat-label">{{ t("i18nManager.statEdited") }}</span>
      </div>
    </section>

    <section class="i18n-filters">
      <el-input
        v-model="query"
        :placeholder="t('i18nManager.searchPlaceholder')"
        clearable
        size="small"
        class="filter-search"
      />
      <el-select
        v-model="namespace"
        size="small"
        class="filter-ns"
        :placeholder="t('i18nManager.allNamespaces')"
        @change="page = 1"
      >
        <el-option :label="t('i18nManager.allNamespaces')" value="" />
        <el-option v-for="ns in namespaces" :key="ns" :label="ns" :value="ns" />
      </el-select>
      <el-select
        v-model="status"
        size="small"
        class="filter-status"
        :placeholder="t('i18nManager.allRows')"
        @change="page = 1"
      >
        <el-option :label="t('i18nManager.allRows')" value="all" />
        <el-option :label="t('i18nManager.onlyMissing')" value="missing" />
        <el-option :label="t('i18nManager.onlyOnlyZh')" value="onlyZh" />
        <el-option :label="t('i18nManager.onlyUnused')" value="unused" />
        <el-option :label="t('i18nManager.onlyEdited')" value="edited" />
      </el-select>
      <span class="filter-count">{{
        t("i18nManager.matchCount", { count: filtered.length })
      }}</span>
    </section>

    <section class="i18n-table-wrap">
      <table class="i18n-table">
        <thead>
          <tr>
            <th class="col-key">{{ t("i18nManager.colKey") }}</th>
            <th class="col-en">{{ t("i18nManager.colEn") }}</th>
            <th class="col-zh">{{ t("i18nManager.colZh") }}</th>
            <th class="col-status">{{ t("i18nManager.colStatus") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in pageRows" :key="row.key" :class="{ edited: row.edited }">
            <td class="col-key">
              <code>{{ row.key }}</code>
            </td>
            <td class="col-en">
              <el-input
                v-model="row.en"
                size="small"
                type="textarea"
                :autosize="{ minRows: 1, maxRows: 4 }"
                @change="onEdit(row, 'gb', $event)"
              />
            </td>
            <td class="col-zh">
              <el-input
                v-model="row.zh"
                size="small"
                type="textarea"
                :autosize="{ minRows: 1, maxRows: 4 }"
                :placeholder="row.en ? '' : t('i18nManager.onlyZhHint')"
                @change="onEdit(row, 'zh', $event)"
              />
            </td>
            <td class="col-status">
              <el-tag v-if="row.edited" size="small" type="warning">{{
                t("i18nManager.tagEdited")
              }}</el-tag>
              <el-tag
                v-else-if="row.unused"
                size="small"
                type="info"
                :title="t('i18nManager.unusedHint')"
                >{{ t("i18nManager.tagUnused") }}</el-tag
              >
              <el-tag v-else-if="!row.zh" size="small" type="danger">{{
                t("i18nManager.tagMissing")
              }}</el-tag>
              <el-tag v-else-if="!row.en" size="small" type="info">{{
                t("i18nManager.tagOnlyZh")
              }}</el-tag>
              <el-tag v-else size="small" type="success">{{ t("i18nManager.tagDone") }}</el-tag>
            </td>
          </tr>
          <tr v-if="!pageRows.length">
            <td colspan="4" class="empty">{{ t("i18nManager.noRows") }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <footer class="i18n-pager">
      <el-pagination
        v-model:current-page="page"
        :page-size="pageSize"
        :total="filtered.length"
        layout="prev, pager, next"
        background
        small
      />
    </footer>
  </div>
</template>

<script setup lang="ts">
// A translation workbench. Edits are runtime overrides (localStorage) so a text
// can be tried against the live UI without a rebuild; "导出补丁" turns them into
// the JSON the maintainer pastes back into locales/gb.json and locales/zh.json.
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import {
  DEFAULT_LOCALE,
  messageOverrides,
  setMessageOverride,
  shippedCatalogue,
  clearMessageOverrides,
  type MessageTree,
} from "../../i18n";
import unusedCatalogue from "../../i18n/unused-keys.json";

const { t } = useI18n();

interface Row {
  key: string;
  namespace: string;
  en: string;
  zh: string;
  edited: boolean;
  unused: boolean;
}

function flatten(
  tree: MessageTree,
  prefix = "",
  out: Map<string, string> = new Map(),
): Map<string, string> {
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") out.set(path, value);
    else if (value && typeof value === "object") flatten(value as MessageTree, path, out);
  }
  return out;
}

const shipped = {
  gb: flatten(shippedCatalogue("gb")),
  zh: flatten(shippedCatalogue("zh")),
};
const overrides = messageOverrides();

const keys = [...new Set([...shipped.gb.keys(), ...shipped.zh.keys()])].sort();

// Written by `python tools/i18n_audit.py --write-unused`: the keys no t() call
// site asks for, so a "missing translation" on one of them is not work.
const deadKeys = new Set<string>((unusedCatalogue as { keys?: string[] }).keys ?? []);

const rows = ref<Row[]>(
  keys.map((key) => ({
    key,
    namespace: key.split(".")[0],
    en: overrides.gb?.[key] ?? shipped.gb.get(key) ?? "",
    zh: overrides.zh?.[key] ?? shipped.zh.get(key) ?? "",
    edited: Boolean(overrides.gb?.[key] || overrides.zh?.[key]),
    unused: deadKeys.has(key),
  })),
);

const stats = computed(() => {
  let translated = 0;
  let onlyZh = 0;
  let unused = 0;
  let spacers = 0;
  for (const row of rows.value) {
    if (row.unused) {
      unused += 1;
      continue;
    }
    // A key empty in both catalogues is a compositor piece ("… " + a <strong>
    // fragment), not a translation gap.
    if (!row.en && !row.zh) {
      spacers += 1;
      continue;
    }
    if (row.zh) translated += 1;
    if (!row.en) onlyZh += 1;
  }
  const live = rows.value.length - unused - spacers;
  return {
    total: rows.value.length,
    translated,
    missing: live - translated,
    onlyZh,
    unused,
  };
});

const editedCount = computed(() => rows.value.filter((row) => row.edited).length);
const namespaces = computed(() => [...new Set(rows.value.map((row) => row.namespace))].sort());

const query = ref("");
const namespace = ref("");
const status = ref<"all" | "missing" | "onlyZh" | "edited" | "unused">("all");
const page = ref(1);
const pageSize = 60;

const filtered = computed(() => {
  const needle = query.value.trim().toLowerCase();
  return rows.value.filter((row) => {
    if (namespace.value && row.namespace !== namespace.value) return false;
    if (status.value === "missing" && (row.zh || (!row.en && !row.zh))) return false;
    if (status.value === "onlyZh" && (row.en || (!row.en && !row.zh))) return false;
    if (status.value === "unused" && !row.unused) return false;
    if (status.value === "edited" && !row.edited) return false;
    if (!needle) return true;
    return (
      row.key.toLowerCase().includes(needle) ||
      row.en.toLowerCase().includes(needle) ||
      row.zh.toLowerCase().includes(needle)
    );
  });
});

const pageRows = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize, page.value * pageSize),
);

function onEdit(row: Row, locale: "gb" | "zh", _value: string): void {
  const text = locale === "gb" ? row.en : row.zh;
  setMessageOverride(locale, row.key, text);
  row.edited =
    text !== (shipped[locale].get(row.key) ?? "") ||
    row.edited ||
    Boolean(messageOverrides()[locale]?.[row.key]);
  // Re-derive: dropping back to the shipped text clears the edit.
  const live = messageOverrides();
  row.en = live.gb?.[row.key] ?? shipped.gb.get(row.key) ?? "";
  row.zh = live.zh?.[row.key] ?? shipped.zh.get(row.key) ?? "";
  row.edited = Boolean(live.gb?.[row.key] || live.zh?.[row.key]);
}

function patchJson(): string {
  const live = messageOverrides();
  const payload: Record<string, Record<string, string>> = {};
  for (const locale of ["gb", "zh"] as const) {
    const bucket = live[locale];
    if (bucket && Object.keys(bucket).length) payload[locale] = bucket;
  }
  return JSON.stringify(payload, null, 2);
}

function downloadPatch(): void {
  const blob = new Blob([patchJson()], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "i18n-overrides.json";
  link.click();
  URL.revokeObjectURL(url);
}

async function copyMissing(): Promise<void> {
  const missing = rows.value.filter((row) => !row.zh).map((row) => row.key);
  try {
    await navigator.clipboard.writeText(missing.join("\n"));
  } catch {
    // Clipboard can be refused in an unfocused window; the list is still visible.
  }
}

function clearEdits(): void {
  clearMessageOverrides();
  const live = messageOverrides();
  for (const row of rows.value) {
    row.en = live.gb?.[row.key] ?? shipped.gb.get(row.key) ?? "";
    row.zh = live.zh?.[row.key] ?? shipped.zh.get(row.key) ?? "";
    row.edited = false;
  }
}

// DEFAULT_LOCALE is imported so the workbench reports the same English source
// the runtime falls back to.
void DEFAULT_LOCALE;
</script>

<style scoped>
.i18n-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 20px 24px;
  gap: 14px;
  overflow: hidden;
}

.i18n-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}

.i18n-head h1 {
  margin: 0 0 4px;
  font-size: 20px;
  color: var(--color-text-primary);
}

.i18n-sub {
  margin: 0;
  font-size: 12px;
  color: var(--color-text-secondary);
  max-width: 720px;
}

.i18n-head-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.i18n-stats {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.stat {
  display: flex;
  flex-direction: column;
  padding: 8px 14px;
  border: 1px solid var(--color-border-primary);
  border-radius: 6px;
  min-width: 96px;
}

.stat-value {
  font-size: 18px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.stat-value.ok {
  color: var(--color-success, #2e7d32);
}
.stat-value.warn {
  color: var(--color-danger, #c62828);
}
.stat-value.muted {
  color: var(--color-text-secondary);
}
.stat-value.edit {
  color: #e6a23c;
}

.stat-label {
  font-size: 11px;
  color: var(--color-text-secondary);
}

.i18n-filters {
  display: flex;
  gap: 8px;
  align-items: center;
}

.filter-search {
  max-width: 280px;
}
.filter-ns {
  width: 180px;
}
.filter-status {
  width: 150px;
}

.filter-count {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.i18n-table-wrap {
  flex: 1;
  overflow: auto;
  border: 1px solid var(--color-border-primary);
  border-radius: 6px;
}

.i18n-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.i18n-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  text-align: left;
  padding: 8px;
  background: var(--color-background-secondary);
  color: var(--color-text-secondary);
  font-weight: 500;
  border-bottom: 1px solid var(--color-border-primary);
}

.i18n-table td {
  padding: 6px 8px;
  border-bottom: 1px solid var(--color-border-light, var(--color-border-primary));
  vertical-align: top;
}

.i18n-table tr.edited td {
  background: rgba(230, 162, 60, 0.08);
}

.col-key {
  width: 26%;
}
.col-en,
.col-zh {
  width: 32%;
}
.col-status {
  width: 10%;
  white-space: nowrap;
}

.col-key code {
  font-size: 11px;
  word-break: break-all;
  color: var(--color-text-secondary);
}

.empty {
  text-align: center;
  padding: 24px;
  color: var(--color-text-secondary);
}

.i18n-pager {
  display: flex;
  justify-content: flex-end;
}
</style>
