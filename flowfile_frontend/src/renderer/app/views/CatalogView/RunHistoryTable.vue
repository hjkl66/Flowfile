<template>
  <div class="run-history-table">
    <!-- Summary cards -->
    <div v-if="!isCollapsed" class="summary-cards">
      <div class="summary-card">
        <i class="fa-solid fa-clock-rotate-left summary-icon"></i>
        <div class="summary-info">
          <span class="summary-value">
            <span v-if="listPending" class="skeleton-value"></span>
            <template v-else>{{ total }}</template>
          </span>
          <span class="summary-label">{{ t("runHistory.total") }}</span>
        </div>
      </div>
      <div class="summary-card">
        <i class="fa-solid fa-circle-check summary-icon success-icon"></i>
        <div class="summary-info">
          <span class="summary-value">
            <span v-if="listPending" class="skeleton-value"></span>
            <template v-else>{{ totalSuccess }}</template>
          </span>
          <span class="summary-label">{{ t("runHistory.successful") }}</span>
        </div>
      </div>
      <div class="summary-card">
        <i class="fa-solid fa-circle-xmark summary-icon failure-icon"></i>
        <div class="summary-info">
          <span class="summary-value">
            <span v-if="listPending" class="skeleton-value"></span>
            <template v-else>{{ totalFailed }}</template>
          </span>
          <span class="summary-label">{{ t("runHistory.failed") }}</span>
        </div>
      </div>
      <div class="summary-card">
        <i class="fa-solid fa-spinner summary-icon running-icon"></i>
        <div class="summary-info">
          <span class="summary-value">
            <span v-if="listPending" class="skeleton-value"></span>
            <template v-else>{{ totalRunning }}</template>
          </span>
          <span class="summary-label">{{ t("runHistory.running") }}</span>
        </div>
      </div>
      <div v-if="totalCancelled > 0" class="summary-card" data-testid="summary-cancelled">
        <i class="fa-solid fa-ban summary-icon cancelled-icon"></i>
        <div class="summary-info">
          <span class="summary-value">{{ totalCancelled }}</span>
          <span class="summary-label">{{ t("runHistory.cancelled") }}</span>
        </div>
      </div>
    </div>

    <!-- Filter bar -->
    <div v-if="!isCollapsed" class="filter-bar">
      <el-select
        :model-value="triggerFilter"
        :placeholder="t('runHistory.allTriggers')"
        clearable
        size="small"
        style="width: 240px"
        @update:model-value="handleFilterChange"
      >
        <el-option :label="t('runHistory.scheduledRuns')" value="scheduled" />
        <el-option :label="t('runHistory.manualRuns')" value="manual" />
        <el-option :label="t('runHistory.onDemandRuns')" value="on_demand" />
        <el-option
          v-if="showDispatched"
          :label="t('runHistory.dispatchedRuns')"
          value="dispatched"
        />
        <el-option :label="t('runHistory.designerRuns')" value="in_designer_run" />

        <el-option-group
          v-if="!scheduleId && catalogStore.enrichedSchedules.length > 0"
          :label="t('runHistory.specificSchedule')"
        >
          <el-option
            v-for="s in catalogStore.enrichedSchedules"
            :key="s.id"
            :label="`${s.flowName}: ${getScheduleDisplayName(s, s.id)}`"
            :value="`schedule:${s.id}`"
          />
        </el-option-group>
      </el-select>
      <el-input
        v-if="!isScheduleMode && registrationId === undefined"
        v-model="searchText"
        :placeholder="t('runHistory.searchByFlowName')"
        clearable
        size="small"
        style="width: 240px"
      />
    </div>

    <div v-if="listFailed" class="overview-error" role="alert">
      <span>Couldn't load runs: {{ listError }}</span>
      <button class="btn btn-secondary btn-sm" @click="retryList">
        {{ t("common.retry") }}
      </button>
    </div>
    <!-- Empty state -->
    <div v-else-if="!listPending && runs.length === 0" class="empty-state">
      <i class="fa-solid fa-clock-rotate-left empty-icon"></i>
      <h3>{{ t("runHistory.emptyTitle") }}</h3>
      <p>{{ t("runHistory.emptyBody") }}</p>
    </div>

    <!-- Runs table; while pending it holds placeholder rows in the same frame -->
    <div
      v-else
      class="runs-table"
      :aria-busy="listPending"
      :data-testid="listPending ? 'runs-pending' : undefined"
    >
      <div class="table-header">
        <span class="col-status">{{ t("runHistory.colStatus") }}</span>
        <span class="col-flow">{{ t("runHistory.colFlow") }}</span>
        <span class="col-trigger">{{ t("runHistory.colTriggeredBy") }}</span>
        <span class="col-schedule">{{ t("runHistory.colSchedule") }}</span>
        <span class="col-started">{{ t("runHistory.colStarted") }}</span>
        <span class="col-duration">{{ t("runHistory.colDuration") }}</span>
        <span class="col-nodes" :title="t('runHistory.nodesHint')">{{
          t("runHistory.colNodes")
        }}</span>
        <span class="col-version">{{ t("runHistory.colVersion") }}</span>
        <span class="col-actions"></span>
      </div>
      <template v-if="listPending">
        <div v-for="i in pendingRowCount" :key="`pending-${i}`" class="table-row pending-row">
          <span class="skeleton-block pending-cell"></span>
          <span class="skeleton-block pending-cell pending-cell--wide"></span>
        </div>
      </template>
      <div v-for="run in runs" :key="run.id" class="table-row">
        <div class="col-status">
          <span class="status-badge" :class="runStatusClass(run)">
            <i :class="runStatusIcon(run)" />
            {{ runStatusText(run) }}
          </span>
        </div>
        <div class="col-flow">
          <el-tooltip
            :content="run.flow_name"
            placement="top"
            :disabled="!truncatedIds.has(run.id)"
            :show-after="300"
          >
            <span
              class="flow-name flow-link"
              @mouseenter="checkTruncation($event, run.id)"
              @click.stop="run.registration_id && $emit('viewFlow', run.registration_id)"
            >
              {{ run.flow_name }}
            </span>
          </el-tooltip>
        </div>
        <div class="col-trigger">
          <i :class="runTypeIcon(run.run_type)" class="trigger-icon" />
          {{ formatRunType(run.run_type) }}
        </div>
        <div class="col-schedule">
          <template v-if="run.schedule_id">
            <span class="schedule-link" @click.stop="$emit('viewScheduleRuns', run.schedule_id)">
              {{
                getScheduleDisplayName(
                  catalogStore.getScheduleById(run.schedule_id),
                  run.schedule_id,
                )
              }}
            </span>
          </template>
          <span v-else class="no-schedule">--</span>
        </div>
        <div class="col-started">
          {{ formatDate(run.started_at) }}
        </div>
        <div class="col-duration">
          {{ formatDuration(run.duration_seconds) }}
        </div>
        <div class="col-nodes">{{ run.nodes_completed }} / {{ run.number_of_nodes }}</div>
        <div class="col-version">
          <span
            v-if="run.has_snapshot"
            class="snapshot-link"
            :title="t('runHistory.openVersionInDesigner')"
            @click.stop="$emit('openSnapshot', run.id)"
          >
            <i class="fa-solid fa-code-branch" /> {{ t("runHistory.view") }}
          </span>
          <span v-else class="no-snapshot">--</span>
        </div>
        <div class="col-actions">
          <el-tooltip :content="t('runHistory.viewRunDetails')" placement="top" :show-after="300">
            <button class="btn-icon-inline" @click.stop="$emit('viewRun', run.id)">
              <i class="fa-solid fa-arrow-right"></i>
            </button>
          </el-tooltip>
        </div>
      </div>
    </div>

    <div v-if="listPending && pendingExpandable" class="expand-bar" aria-hidden="true">
      <button class="expand-btn pending-expand" tabindex="-1" disabled>
        {{ t("runHistory.showAll") }}
      </button>
    </div>

    <!-- Expand / Collapse toggle -->
    <div v-if="collapsible && !listPending && allRuns.length > COLLAPSED_LIMIT" class="expand-bar">
      <button class="expand-btn" @click="expanded = !expanded">
        <i :class="expanded ? 'fa-solid fa-chevron-up' : 'fa-solid fa-chevron-down'" />
        {{ expanded ? t("runHistory.showLess") : t("runHistory.showAllRuns", { count: total }) }}
      </button>
    </div>

    <!-- Pagination (only when expanded or non-collapsible) -->
    <div v-if="!isCollapsed && total > catalogStore.runsPageSize" class="pagination-bar">
      <button class="page-btn" :disabled="page <= 1" @click="goToPage(1)">
        <i class="fa-solid fa-angles-left" />
      </button>
      <button class="page-btn" :disabled="page <= 1" @click="goToPage(page - 1)">
        <i class="fa-solid fa-angle-left" />
      </button>
      <span class="page-info">
        {{ t("runHistory.pageInfo", { page, total: totalPages }) }}
      </span>
      <button class="page-btn" :disabled="page >= totalPages" @click="goToPage(page + 1)">
        <i class="fa-solid fa-angle-right" />
      </button>
      <button class="page-btn" :disabled="page >= totalPages" @click="goToPage(totalPages)">
        <i class="fa-solid fa-angles-right" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useCatalogStore } from "../../stores/catalog-store";
import type { FlowRun } from "../../types";
import { isHubRow } from "./hubRows";
import { RUN_OUTCOME_BADGE, RUN_OUTCOME_ICON, RUN_OUTCOME_LABEL, runOutcome } from "./runStatus";
import {
  formatDate,
  formatDuration,
  formatRunType,
  getScheduleDisplayName,
  runTypeIcon,
} from "./catalog-formatters";

const COLLAPSED_LIMIT = 5;

const { t } = useI18n();

const props = defineProps<{
  registrationId?: number;
  scheduleId?: number;
  collapsible?: boolean;
}>();

const expanded = ref(false);
const truncatedIds = ref(new Set<number>());

function checkTruncation(event: MouseEvent, id: number) {
  const el = event.currentTarget as HTMLElement;
  const next = new Set(truncatedIds.value);
  if (el.scrollWidth > el.clientWidth) {
    next.add(id);
  } else {
    next.delete(id);
  }
  truncatedIds.value = next;
}

defineEmits(["viewRun", "viewFlow", "viewScheduleRuns", "openSnapshot"]);

const catalogStore = useCatalogStore();

// Server-side flow-name search (debounced) for the global Run History tab.
const searchText = ref(catalogStore.runsSearch ?? "");
let searchDebounce: ReturnType<typeof setTimeout> | null = null;
watch(searchText, (val) => {
  if (searchDebounce) clearTimeout(searchDebounce);
  searchDebounce = setTimeout(() => catalogStore.setRunsSearch(val), 300);
});

const isScheduleMode = computed(() => props.scheduleId !== undefined);
// A flow page reads its own slice, so it never shows the global page or another flow's runs.
const isFlowMode = computed(() => !isScheduleMode.value && props.registrationId !== undefined);

const flowPage = computed(() =>
  isFlowMode.value ? catalogStore.flowRunsPageFor(props.registrationId!) : null,
);

const allRuns = computed(() => {
  if (isScheduleMode.value) return catalogStore.scheduleRuns;
  if (isFlowMode.value) return flowPage.value?.items ?? [];
  return catalogStore.runs;
});

const isCollapsed = computed(() => props.collapsible && !expanded.value);

// Not loaded is not empty: the global page waits on the overview, a flow's or schedule's on its own load.
const listPending = computed(() => {
  if (isScheduleMode.value) return catalogStore.scheduleRunsScheduleId !== props.scheduleId;
  if (isFlowMode.value) return flowPage.value === null;
  return allRuns.value.length === 0 && !catalogStore.overviewLoaded;
});

// A flow's own run count sizes its placeholder, so the sections below it stay put when the runs land.
const expectedRuns = computed((): number | null =>
  isFlowMode.value
    ? (catalogStore.allFlows.find((f) => f.id === props.registrationId)?.run_count ?? null)
    : null,
);
const pendingRowCount = computed(() => {
  const cap = isCollapsed.value ? COLLAPSED_LIMIT : catalogStore.runsPageSize;
  return Math.max(1, Math.min(expectedRuns.value ?? COLLAPSED_LIMIT, cap));
});
const pendingExpandable = computed(
  () => !!props.collapsible && (expectedRuns.value ?? 0) > COLLAPSED_LIMIT,
);

const listError = computed((): string | null => {
  if (isScheduleMode.value) return catalogStore.scheduleRunsError;
  if (isFlowMode.value) return catalogStore.flowRunsError;
  return catalogStore.overviewFailed ? catalogStore.overviewError : catalogStore.runsError;
});

// A failed load with nothing to show offers a retry; a failed refresh keeps the rows it had.
const listFailed = computed(
  () => listError.value !== null && (listPending.value || allRuns.value.length === 0),
);

function retryList() {
  if (isScheduleMode.value) catalogStore.loadScheduleRuns(props.scheduleId!);
  else if (isFlowMode.value) catalogStore.loadFlowRuns(props.registrationId!);
  else if (catalogStore.overviewFailed) catalogStore.initialize(true);
  else catalogStore.loadRuns();
}

/** The value for the mode shown: a schedule's, the flow page's, or the global page's. */
function byMode<T>(schedule: T, flow: T, global: T): T {
  if (isScheduleMode.value) return schedule;
  return isFlowMode.value ? flow : global;
}

const runs = computed(() => {
  if (listPending.value) return [];
  return isCollapsed.value ? allRuns.value.slice(0, COLLAPSED_LIMIT) : allRuns.value;
});
const total = computed(() =>
  byMode(catalogStore.scheduleRunsTotal, flowPage.value?.total ?? 0, catalogStore.runsTotal),
);
const totalSuccess = computed(() =>
  byMode(
    catalogStore.scheduleRunsTotalSuccess,
    flowPage.value?.total_success ?? 0,
    catalogStore.runsTotalSuccess,
  ),
);
const totalFailed = computed(() =>
  byMode(
    catalogStore.scheduleRunsTotalFailed,
    flowPage.value?.total_failed ?? 0,
    catalogStore.runsTotalFailed,
  ),
);
const totalRunning = computed(() =>
  byMode(
    catalogStore.scheduleRunsTotalRunning,
    flowPage.value?.total_running ?? 0,
    catalogStore.runsTotalRunning,
  ),
);
const totalCancelled = computed(() =>
  byMode(
    catalogStore.scheduleRunsTotalCancelled,
    flowPage.value?.total_cancelled ?? 0,
    catalogStore.runsTotalCancelled,
  ),
);
const page = computed(() =>
  byMode(catalogStore.scheduleRunsPage, catalogStore.flowRunsPage, catalogStore.runsPage),
);
const totalPages = computed(() =>
  byMode(
    catalogStore.scheduleRunsTotalPages,
    Math.max(1, Math.ceil(total.value / catalogStore.runsPageSize)),
    catalogStore.runsTotalPages,
  ),
);
const triggerFilter = computed(() =>
  byMode(
    catalogStore.scheduleRunsTriggerFilter,
    catalogStore.flowRunsTriggerFilter,
    catalogStore.runsTriggerFilter,
  ),
);
/** A run a hub sent to a server: a filter only where a hub's catalog shows or such a run is listed. */
const showDispatched = computed(
  () =>
    triggerFilter.value === "dispatched" ||
    catalogStore.tree.some(isHubRow) ||
    allRuns.value.some((run) => run.run_type === "dispatched"),
);

function handleFilterChange(value: string | null) {
  if (isScheduleMode.value) {
    catalogStore.setScheduleTriggerFilter(value, props.scheduleId!);
  } else if (isFlowMode.value) {
    catalogStore.setFlowRunsTriggerFilter(value, props.registrationId!);
  } else {
    catalogStore.setTriggerFilter(value);
  }
}

function goToPage(p: number) {
  if (isScheduleMode.value) {
    catalogStore.setScheduleRunsPage(p, props.scheduleId!);
  } else if (isFlowMode.value) {
    catalogStore.setFlowRunsPage(p, props.registrationId!);
  } else {
    catalogStore.setRunsPage(p);
  }
}

function runStatusClass(run: FlowRun): string {
  return RUN_OUTCOME_BADGE[runOutcome(run.success, run.cancelled)];
}

function runStatusText(run: FlowRun): string {
  return RUN_OUTCOME_LABEL[runOutcome(run.success, run.cancelled)];
}

function runStatusIcon(run: FlowRun): string {
  return RUN_OUTCOME_ICON[runOutcome(run.success, run.cancelled)];
}
</script>

<style scoped>
/* Summary card padding override */
.summary-card {
  padding: var(--spacing-4);
}

.summary-icon {
  font-size: var(--font-size-xl);
}

.summary-value {
  font-size: var(--font-size-xl);
}

.summary-cards {
  margin-bottom: var(--spacing-6);
}

/* Empty state override */
.empty-state {
  padding: var(--spacing-8) var(--spacing-4);
  color: var(--color-text-secondary);
}

.empty-icon {
  font-size: 48px;
  color: var(--color-primary);
  opacity: 0.5;
  margin-bottom: var(--spacing-4);
}

.empty-state p {
  max-width: 400px;
  margin-left: auto;
  margin-right: auto;
}

/* Filter bar */
.filter-bar {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  margin-bottom: var(--spacing-4);
}

/* Flow column */
.col-flow {
  min-width: 0;
  overflow: hidden;
}

.flow-name {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Schedule column */
.col-schedule {
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.schedule-link {
  color: var(--color-primary);
  cursor: pointer;
  transition: opacity var(--transition-fast);
  user-select: none;
}

.schedule-link:hover {
  opacity: 0.8;
  text-decoration: underline;
}

.no-schedule {
  color: var(--color-text-muted);
}

/* Expand / Collapse */
.pending-row {
  min-height: 49px;
}

.pending-cell {
  height: 14px;
  width: 64px;
}

.pending-cell--wide {
  width: 55%;
}

.pending-expand {
  visibility: hidden;
}

.expand-bar {
  display: flex;
  justify-content: center;
  padding: var(--spacing-3) 0;
}

.expand-btn {
  display: flex;
  align-items: center;
  gap: var(--spacing-1);
  padding: var(--spacing-1) var(--spacing-3);
  border: 1px solid var(--color-border-primary);
  border-radius: var(--border-radius-md);
  background: var(--color-background-primary);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.expand-btn:hover {
  border-color: var(--color-primary);
  color: var(--color-primary);
}

/* Grid column template */
.table-header,
.table-row {
  grid-template-columns: 100px 1fr 110px 1fr 150px 90px 80px 70px 40px;
}
</style>
