<template>
  <div v-if="isAdmin" class="pool-root">
    <div v-if="loadError" class="pool-banner">
      <i class="fa-solid fa-circle-exclamation"></i>
      <span>{{ loadError }}</span>
    </div>

    <div class="pool-stats">
      <el-tooltip placement="top" :show-after="400" :content="serviceTooltip">
        <div class="pool-stat" :class="{ 'pool-stat--down': serviceDown }">
          <div class="pool-stat__icon">
            <i :class="serviceDown ? 'fa-solid fa-plug-circle-xmark' : 'fa-solid fa-server'"></i>
          </div>
          <div class="pool-stat__body">
            <div class="pool-stat__value">{{ serviceStatusText }}</div>
            <div class="pool-stat__label">{{ t("workerPool.status") }}</div>
          </div>
        </div>
      </el-tooltip>

      <el-tooltip placement="top" :show-after="400" :content="t('workerPool.jobsRunningHint')">
        <div class="pool-stat">
          <div class="pool-stat__icon"><i class="fa-solid fa-bolt"></i></div>
          <div class="pool-stat__body">
            <div class="pool-stat__value">
              {{ serviceDown ? "—" : state ? state.activeTasks : "…" }}
            </div>
            <div class="pool-stat__label">{{ t("workerPool.jobsRunning") }}</div>
          </div>
        </div>
      </el-tooltip>

      <el-tooltip
        v-if="state && poolEnabled"
        placement="top"
        :show-after="400"
        :content="warmTooltip"
      >
        <div class="pool-stat">
          <div class="pool-stat__icon"><i class="fa-solid fa-layer-group"></i></div>
          <div class="pool-stat__body">
            <div class="pool-stat__value">
              {{ serviceDown ? "—" : aliveCount
              }}<span v-if="!serviceDown" class="pool-stat__value-suffix">/ {{ state.size }}</span>
            </div>
            <div class="pool-stat__label">{{ t("workerPool.warmProcesses") }}</div>
            <div v-if="warmSub" class="pool-stat__sub">{{ warmSub }}</div>
          </div>
        </div>
      </el-tooltip>

      <el-tooltip
        v-if="state && !poolEnabled"
        placement="top"
        :show-after="400"
        :content="t('workerPool.poolOffHint')"
      >
        <div class="pool-stat">
          <div class="pool-stat__icon"><i class="fa-solid fa-layer-group"></i></div>
          <div class="pool-stat__body">
            <div class="pool-stat__value">{{ t("common.off") }}</div>
            <div class="pool-stat__label">{{ t("workerPool.warmPool") }}</div>
          </div>
        </div>
      </el-tooltip>

      <el-tooltip
        v-if="state && poolEnabled"
        placement="top"
        :show-after="400"
        :content="t('workerPool.poolJobsHint')"
      >
        <div class="pool-stat">
          <div class="pool-stat__icon"><i class="fa-solid fa-clipboard-check"></i></div>
          <div class="pool-stat__body">
            <div class="pool-stat__value">{{ serviceDown ? "—" : state.tasksCompleted }}</div>
            <div class="pool-stat__label">{{ t("workerPool.poolJobsServed") }}</div>
            <div class="pool-stat__sub">{{ t("workerPool.sinceWorkerStart") }}</div>
          </div>
        </div>
      </el-tooltip>
    </div>

    <div v-if="state" class="pool-config">
      <div class="pool-config__header">
        <div>
          <h3 class="pool-card-title">{{ t("workerPool.title") }}</h3>
          <p class="pool-card-description">
            {{ t("workerPool.description") }}
            <br />
            {{ t("workerPool.description2") }}
          </p>
        </div>
        <div class="pool-toggle">
          <span class="pool-toggle__word">{{
            poolEnabled ? t("common.on") : t("common.off")
          }}</span>
          <el-switch
            v-model="poolEnabled"
            :disabled="loading || applying"
            :aria-label="t('workerPool.title')"
            @change="onToggle"
          />
        </div>
      </div>

      <div v-if="poolEnabled" class="pool-size-row">
        <label class="pool-size-label" for="pool-size-input">{{ t("workerPool.keepWarm") }}</label>
        <el-input-number
          id="pool-size-input"
          v-model="desiredSize"
          :min="1"
          :max="32"
          :disabled="applying"
          size="small"
        />
        <span class="pool-size-suffix">{{ t("workerPool.processes") }}</span>
        <el-tooltip :content="t('workerPool.applyHint')" placement="top" :show-after="400">
          <span>
            <el-button
              type="primary"
              size="small"
              :loading="applying"
              :disabled="desiredSize === state.size"
              @click="apply(desiredSize)"
            >
              {{ t("common.apply") }}
            </el-button>
          </span>
        </el-tooltip>
      </div>

      <div v-else class="pool-offstate">
        <p class="pool-offstate__line1">{{ t("workerPool.offLine1") }}</p>
        <p class="pool-offstate__line2">
          {{ t("workerPool.offLine2", { n: desiredSize }) }}
        </p>
      </div>

      <p v-if="state.envOverride" class="pool-hint--warning">
        <i class="fa-solid fa-triangle-exclamation"></i>
        <span v-html="t('workerPool.envOverride')"></span>
      </p>
    </div>

    <div v-if="state && poolEnabled" class="pool-processes">
      <h4 class="pool-processes__title">{{ t("workerPool.poolProcesses") }}</h4>

      <table v-if="state.members.length" class="pool-members">
        <thead>
          <tr>
            <th>{{ t("workerPool.colPid") }}</th>
            <th>{{ t("workerPool.colState") }}</th>
            <th :title="jobsServedTitle">{{ t("workerPool.colJobsServed") }}</th>
            <th :title="idleForTitle">{{ t("workerPool.colIdleFor") }}</th>
            <th :title="memoryTitle">{{ t("workerPool.colMemory") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="member in state.members" :key="member.pid">
            <td>{{ member.pid }}</td>
            <td>
              <span :class="['pool-member-state', `pool-member-state--${member.state}`]">
                {{ memberStateLabel(member.state) }}
              </span>
            </td>
            <td>
              {{
                state.maxTasksPerMember > 0
                  ? `${member.tasksServed} / ${state.maxTasksPerMember}`
                  : member.tasksServed
              }}
            </td>
            <td>{{ member.state === "idle" ? formatIdle(member.idleSeconds) : "—" }}</td>
            <td>{{ member.rssMb === null ? "—" : `${Math.round(member.rssMb)} MB` }}</td>
          </tr>
        </tbody>
      </table>

      <div v-if="state.members.length" class="pool-lifecycle">{{ lifecycleLine }}</div>

      <div v-else class="pool-empty">
        <i class="fa-solid fa-moon"></i>
        <div class="pool-empty__title">{{ t("workerPool.noWarm") }}</div>
        <div class="pool-empty__hint">{{ emptyHint }}</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { ElMessage } from "element-plus";
import { getWorkerPool, setWorkerPool, type WorkerPoolState } from "../../api/system.api";
import { useAuthStore } from "../../stores/auth-store";
import type { StatusSummary } from "./handshakeStatus";

const { t } = useI18n();

const emit = defineEmits<{ (e: "summary", summary: StatusSummary | null): void }>();

const POLL_INTERVAL_MS = 2000;

const authStore = useAuthStore();
// The backend admin-gates /system/worker_pool; hide the card for everyone else.
const isAdmin = computed(() => authStore.isAdmin);

const state = ref<WorkerPoolState | null>(null);
const poolEnabled = ref(false);
const desiredSize = ref(4);
const loading = ref(true);
const applying = ref(false);
const loadError = ref("");
const pollMisses = ref(0);

let pollTimer: ReturnType<typeof setInterval> | null = null;

const hydrate = (next: WorkerPoolState) => {
  pollMisses.value = 0;
  state.value = next;
  poolEnabled.value = next.enabled;
  // Fresh state proves the worker is reachable; drop any stale banner.
  loadError.value = "";
};

const syncSizeInput = (next: WorkerPoolState) => {
  // Only load() and a successful apply() may write the size input: the 2s poll
  // must never clobber an edit the user has not applied yet.
  if (next.size > 0) desiredSize.value = next.size;
};

const load = async () => {
  if (!isAdmin.value) return;
  loading.value = true;
  loadError.value = "";
  try {
    const next = await getWorkerPool();
    hydrate(next);
    syncSizeInput(next);
  } catch {
    loadError.value = t("workerPool.reachFailed");
  } finally {
    loading.value = false;
  }
};

const poll = async () => {
  // Silent refresh: never clobber an in-flight apply, and keep errors quiet
  // (the next successful poll clears any stale banner via hydrate).
  if (!isAdmin.value || applying.value) return;
  try {
    hydrate(await getWorkerPool());
  } catch {
    pollMisses.value += 1; // counted for the service tile only
  }
};

const apply = async (size: number) => {
  applying.value = true;
  try {
    const next = await setWorkerPool(size);
    hydrate(next);
    syncSizeInput(next);
    ElMessage.success(
      size === 1
        ? t("workerPool.setOne")
        : size > 0
          ? t("workerPool.setMany", { n: size })
          : t("workerPool.disabled"),
    );
  } catch {
    ElMessage.error(t("toasts.workerPoolUpdateFailed"));
    await load();
  } finally {
    applying.value = false;
  }
};

const onToggle = (enabled: boolean | string | number) => {
  void apply(enabled ? desiredSize.value : 0);
};

const serviceTooltip = computed(() => t("workerPool.serviceTooltip"));

const serviceDown = computed(() => loadError.value !== "" || pollMisses.value >= 3);
const serviceStatusText = computed(() =>
  serviceDown.value ? t("workerPool.unreachable") : state.value ? t("workerPool.connected") : "…",
);
const aliveCount = computed(() => (state.value ? state.value.idle + state.value.busy : 0));
const warmSub = computed(() => {
  if (!state.value || serviceDown.value) return "";
  if (aliveCount.value === 0) return t("workerPool.startOnDemand");
  return t("workerPool.readyBusy", { idle: state.value.idle, busy: state.value.busy });
});
/** The worker's state in one line, for the Default worker card's folded header. */
const summary = computed<StatusSummary | null>(() => {
  if (serviceDown.value) return { tone: "error", label: t("workerPool.unreachable") };
  if (!state.value) return null;
  if (!state.value.enabled) return { tone: "success", label: t("workerPool.connectedPoolOff") };
  return {
    tone: "success",
    label: t("workerPool.connectedWarm", {
      alive: aliveCount.value,
      size: state.value.size,
    }),
  };
});
watch(summary, (next) => emit("summary", next), { immediate: true });
const ttlText = computed<string | null>(() => {
  const s = state.value?.idleTtlSeconds ?? 0;
  if (s <= 0) return null;
  if (s < 120) return t("workerPool.seconds", { n: Math.round(s) });
  return t("workerPool.minutes", { n: Math.round(s / 60) });
});
const memText = computed<string | null>(() => {
  const mb = state.value?.rssLimitMb ?? 0;
  if (mb <= 0) return null;
  if (mb >= 1024) {
    const gb = mb / 1024;
    return Number.isInteger(gb) ? `${gb} GB` : `${gb.toFixed(1)} GB`;
  }
  return `${mb} MB`;
});
const formatIdle = (s: number) =>
  s < 60 ? `${Math.round(s)}s` : `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
const memberStateLabel = (s: "idle" | "busy") =>
  s === "idle" ? t("workerPool.memberReady") : t("workerPool.memberBusy");

const maxTasksPerMember = computed(() => state.value?.maxTasksPerMember ?? 0);

const warmTooltip = computed(() =>
  ttlText.value
    ? t("workerPool.warmTooltipTtl", { ttl: ttlText.value })
    : t("workerPool.warmTooltip"),
);

const jobsServedTitle = computed(() =>
  maxTasksPerMember.value > 0
    ? t("workerPool.jobsServedTitle", { n: maxTasksPerMember.value })
    : undefined,
);
const idleForTitle = computed(() =>
  ttlText.value ? t("workerPool.idleForTitle", { ttl: ttlText.value }) : undefined,
);
const memoryTitle = computed(() =>
  memText.value ? t("workerPool.memoryTitle", { mem: memText.value }) : undefined,
);

const lifecycleLine = computed(() => {
  const clauses: string[] = [];
  if (ttlText.value) clauses.push(`${ttlText.value} idle`);
  if (maxTasksPerMember.value > 0) clauses.push(`${maxTasksPerMember.value} jobs`);
  if (clauses.length === 0) return t("workerPool.lifecycleDefault");
  return t("workerPool.lifecycle", { clauses: clauses.join(t("workerPool.or")) });
});

const emptyHint = computed(() =>
  ttlText.value ? t("workerPool.emptyHintTtl", { ttl: ttlText.value }) : t("workerPool.emptyHint"),
);

onMounted(() => {
  void load();
  pollTimer = setInterval(poll, POLL_INTERVAL_MS);
});

onUnmounted(() => {
  if (pollTimer !== null) clearInterval(pollTimer);
});
</script>

<style scoped>
.pool-root {
  display: flex;
  flex-direction: column;
}

.pool-banner {
  display: flex;
  align-items: flex-start;
  gap: var(--spacing-2);
  padding: var(--spacing-3) var(--spacing-4);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-sm);
  line-height: var(--line-height-normal);
  background-color: var(--color-danger-light);
  color: var(--color-danger);
  border: 1px solid var(--color-danger);
  margin-bottom: var(--spacing-3);
}

.pool-banner i {
  margin-top: 2px;
  flex-shrink: 0;
}

/* Stat tiles: visual parity with .km-stat in KernelManagerView.vue */
.pool-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: var(--spacing-3);
  margin-bottom: var(--spacing-4);
}

.pool-stat {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
  padding: var(--spacing-3) var(--spacing-4);
  background-color: var(--color-background-primary);
  border: 1px solid var(--color-border-light);
  border-radius: var(--border-radius-lg);
  box-shadow: var(--shadow-xs);
  transition:
    transform var(--transition-base) var(--transition-timing),
    box-shadow var(--transition-base) var(--transition-timing);
}

.pool-stat:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-sm);
}

.pool-stat__icon {
  width: 40px;
  height: 40px;
  border-radius: var(--border-radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  flex-shrink: 0;
  background-color: var(--color-background-tertiary);
  color: var(--color-text-secondary);
}

.pool-stat--down .pool-stat__icon {
  background-color: var(--color-danger-light);
  color: var(--color-danger);
}

.pool-stat__body {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.pool-stat__value {
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
  line-height: 1.1;
}

.pool-stat__value-suffix {
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-muted);
  margin-left: var(--spacing-1);
}

.pool-stat__label {
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  margin-top: var(--spacing-0-5);
}

.pool-stat__sub {
  font-size: var(--font-size-2xs);
  color: var(--color-text-muted);
  margin-top: var(--spacing-0-5);
}

/* Shared card shell for config + processes */
.pool-config,
.pool-processes {
  background: var(--color-background-primary);
  border: 1px solid var(--color-border-light);
  border-radius: var(--border-radius-lg);
  box-shadow: var(--shadow-xs);
  padding: var(--spacing-4) var(--spacing-5);
}

.pool-config {
  margin-bottom: var(--spacing-4);
}

.pool-config__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--spacing-4);
}

.pool-card-title {
  margin: 0 0 var(--spacing-1);
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}

.pool-card-description {
  margin: 0;
  font-size: var(--font-size-md);
  color: var(--color-text-secondary);
  text-wrap: pretty;
}

.pool-toggle {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  flex-shrink: 0;
  white-space: nowrap;
}

.pool-toggle__word {
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-secondary);
  min-width: 2ch;
  text-align: right;
}

.pool-size-row {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
  margin-top: var(--spacing-3);
}

.pool-size-label {
  font-size: var(--font-size-md);
  color: var(--color-text-primary);
}

.pool-size-suffix {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.pool-offstate {
  margin-top: var(--spacing-3);
  padding: var(--spacing-3) var(--spacing-4);
  background: var(--color-background-secondary);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-sm);
}

.pool-offstate__line1 {
  margin: 0;
  color: var(--color-text-primary);
}

.pool-offstate__line2 {
  margin: var(--spacing-1) 0 0;
  color: var(--color-text-secondary);
}

.pool-hint--warning {
  display: flex;
  align-items: flex-start;
  gap: var(--spacing-2);
  margin: var(--spacing-3) 0 0;
  padding: var(--spacing-2) var(--spacing-3);
  background: var(--color-warning-light);
  color: var(--color-warning-dark);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-sm);
}

.pool-hint--warning i {
  margin-top: 2px;
  flex-shrink: 0;
}

.pool-processes__title {
  margin: 0 0 var(--spacing-3);
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}

.pool-members {
  width: 100%;
  border-collapse: collapse;
}

.pool-members th {
  text-align: left;
  font-weight: var(--font-weight-semibold);
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  padding: var(--spacing-1) var(--spacing-2);
  border-bottom: 1px solid var(--color-border-light);
}

.pool-members td {
  font-size: var(--font-size-md);
  color: var(--color-text-primary);
  padding: var(--spacing-1-5) var(--spacing-2);
  border-bottom: 1px solid var(--color-border-light);
}

.pool-member-state {
  display: inline-block;
  padding: 1px var(--spacing-2);
  border-radius: var(--border-radius-full);
  font-size: var(--font-size-xs);
}

.pool-member-state--idle {
  background: var(--color-success-light);
  color: var(--color-success-dark);
}

.pool-member-state--busy {
  background: var(--color-info-light);
  color: var(--color-info);
}

.pool-lifecycle {
  margin-top: var(--spacing-3);
  padding-top: var(--spacing-2);
  border-top: 1px solid var(--color-border-light);
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
}

.pool-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: var(--spacing-6) var(--spacing-4);
  gap: var(--spacing-1);
}

.pool-empty i {
  font-size: 20px;
  color: var(--color-text-muted);
  margin-bottom: var(--spacing-1);
}

.pool-empty__title {
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-secondary);
}

.pool-empty__hint {
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  max-width: 46ch;
}
</style>
