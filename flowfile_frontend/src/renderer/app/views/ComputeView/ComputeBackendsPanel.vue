<template>
  <div class="backends-container">
    <header class="backends-heading">
      <div class="backends-heading__icon">
        <i class="fa-solid fa-network-wired" aria-hidden="true"></i>
      </div>
      <div>
        <h2 class="page-title">{{ t("compute.backendsTitle") }}</h2>
        <p class="page-description">
          {{ t("compute.backendsDesc") }}
        </p>
      </div>
    </header>

    <template v-if="isAdmin">
      <div class="backends-group" role="group" aria-labelledby="backends-group-workers">
        <p id="backends-group-workers" class="backends-group__label">
          {{ t("compute.workers") }}
        </p>

        <ComputeCard
          card-id="default-worker"
          :title="t('compute.defaultWorker')"
          icon="fa-solid fa-house-laptop"
          class="default-worker"
          data-testid="default-worker-card"
        >
          <template #description>
            {{ t("compute.defaultWorkerDesc") }}
          </template>
          <template #meta="{ open }">
            <span
              v-if="!open && poolSummary"
              :class="['compute-chip', `compute-chip--${poolSummary.tone}`]"
              data-testid="default-worker-summary"
              >{{ poolSummary.label }}</span
            >
            <span class="backends-count">{{ t("compute.builtIn") }}</span>
          </template>
          <WorkerPoolCard @summary="poolSummary = $event" />
        </ComputeCard>

        <ComputeCard
          card-id="configured-workers"
          :title="t('compute.otherWorkers')"
          icon="fa-solid fa-server"
          data-testid="configured-workers-card"
        >
          <template #description>
            {{ t("compute.otherWorkersDesc") }}
          </template>
          <template #meta="{ open }">
            <span
              v-if="!open && summary"
              :class="['compute-chip', `compute-chip--${summary.tone}`]"
              data-testid="configured-workers-summary"
              >{{ summary.label }}</span
            >
            <span v-if="!loading || backends.length" class="backends-count">{{
              t("compute.workerCount", { n: backends.length })
            }}</span>
          </template>

          <div v-if="loadError" class="backends-banner" role="alert">
            <i class="fa-solid fa-circle-exclamation" aria-hidden="true"></i
            ><span>{{ loadError }}</span>
          </div>
          <p v-if="loading && !backends.length" class="backends-loading">
            {{ t("compute.loadingWorkers") }}
          </p>
          <ul
            v-if="backends.length"
            class="backends-list"
            :aria-label="t('compute.configuredWorkersAria')"
          >
            <li
              v-for="backend in backends"
              :key="backend.id"
              class="backend-worker"
              :class="{ 'is-open': openRows[backend.id] }"
              :data-testid="`backend-row-${backend.id}`"
            >
              <div class="backend-worker__header" @click="onRowHeaderClick(backend.id, $event)">
                <button
                  type="button"
                  class="backend-worker__toggle"
                  :aria-expanded="!!openRows[backend.id]"
                  :aria-controls="rowDetailsId(backend.id)"
                  :aria-label="
                    openRows[backend.id]
                      ? t('compute.rowToggleHide', { id: backend.id })
                      : t('compute.rowToggleShow', { id: backend.id })
                  "
                  @click="toggleRow(backend.id)"
                >
                  <i class="fa-solid fa-chevron-right" aria-hidden="true"></i>
                </button>
                <div class="backend-worker__identity">
                  <h4 class="backend-worker__name">
                    <code>{{ backend.id }}</code>
                    <span
                      v-if="backend.source === 'remote'"
                      class="compute-chip compute-chip--neutral"
                      :data-testid="`backend-managed-${backend.id}`"
                      >Managed elsewhere</span
                    >
                  </h4>
                  <div class="backends-url">{{ backend.url }}</div>
                </div>
                <span
                  v-if="!openRows[backend.id]"
                  :class="['compute-chip', `compute-chip--${rowStatus(backend.id).tone}`]"
                  :data-testid="`backend-status-${backend.id}`"
                  >{{ rowStatus(backend.id).label }}</span
                >
                <div class="backends-actions">
                  <el-button
                    size="small"
                    :loading="busy[backend.id]"
                    :aria-label="t('compute.handshakeAria', { id: backend.id })"
                    @click="onHandshake(backend.id)"
                  >
                    <i class="fa-solid fa-rotate" aria-hidden="true"></i>
                    {{ t("compute.handshake") }}
                  </el-button>
                  <el-button
                    v-if="backend.source !== 'remote'"
                    size="small"
                    type="danger"
                    plain
                    :loading="busy[backend.id]"
                    :aria-label="t('compute.removeAria', { id: backend.id })"
                    @click="onRemove(backend.id)"
                    >{{ t("compute.remove") }}</el-button
                  >
                </div>
              </div>
              <el-collapse-transition>
                <div
                  v-show="openRows[backend.id]"
                  :id="rowDetailsId(backend.id)"
                  class="backend-worker__details"
                >
                  <dl class="backend-worker__facts">
                    <div :data-testid="`backend-server-files-${backend.id}`">
                      <dt>{{ t("compute.seesServerFiles") }}</dt>
                      <dd>{{ serverFilesLabel(backend, verdicts[backend.id]) }}</dd>
                    </div>
                  </dl>
                  <BackendHandshakeStatus :verdict="verdicts[backend.id]" />
                </div>
              </el-collapse-transition>
            </li>
          </ul>
          <div v-else-if="!loading && !loadError" class="backends-empty">
            <i class="fa-solid fa-server" aria-hidden="true"></i>
            <div class="backends-empty__title">{{ t("compute.noWorkersTitle") }}</div>
            <p>{{ t("compute.noWorkersBody") }}</p>
          </div>

          <div class="backends-add" :class="{ 'is-open': addOpen }">
            <button
              type="button"
              class="backends-add__toggle"
              :aria-expanded="addOpen"
              aria-controls="backends-add-form"
              data-testid="backends-add-toggle"
              @click="addOpen = !addOpen"
            >
              <span class="compute-card__icon"
                ><i class="fa-solid fa-plus" aria-hidden="true"></i
              ></span>
              <span class="backends-add__intro">
                <span id="add-worker-title" class="backends-add__title">{{
                  t("compute.addWorker")
                }}</span>
                <span class="backends-add__hint">{{ t("compute.addWorkerHint") }}</span>
              </span>
              <i class="fa-solid fa-chevron-down backends-add__chevron" aria-hidden="true"></i>
            </button>
            <el-collapse-transition>
              <form
                v-show="addOpen"
                id="backends-add-form"
                aria-labelledby="add-worker-title"
                @submit.prevent="onAdd"
              >
                <div class="backends-add__body">
                  <div class="backends-add__fields">
                    <label class="compute-field">
                      <span class="compute-field__label">{{ t("compute.name") }}</span>
                      <el-input v-model="form.name" v-bind="NO_AUTOFILL" placeholder="team"
                        ><template #prepend>worker:</template></el-input
                      >
                    </label>
                    <label class="compute-field">
                      <span class="compute-field__label">{{ t("compute.workerUrl") }}</span>
                      <el-input
                        v-model="form.url"
                        v-bind="NO_AUTOFILL"
                        placeholder="https://worker.example.com"
                      />
                      <span v-if="plainHttp" class="compute-field__hint backends-field__warning">
                        {{ t("compute.plainHttpWarning") }}
                      </span>
                    </label>
                    <label class="compute-field">
                      <span class="compute-field__label">{{ t("compute.bearerToken") }}</span>
                      <el-input
                        v-model="form.token"
                        v-bind="NO_AUTOFILL"
                        type="password"
                        show-password
                        :placeholder="t('compute.workerTokenPlaceholder')"
                      />
                    </label>
                  </div>

                  <div class="backends-options">
                    <div class="backends-option">
                      <el-checkbox
                        v-model="form.shares_core_disk"
                        data-testid="backend-server-files-input"
                        aria-describedby="backend-server-files-hint"
                        >{{ t("compute.seesServerFiles") }}</el-checkbox
                      >
                      <p id="backend-server-files-hint" class="compute-field__hint">
                        {{ t("compute.seesServerFilesHint") }}
                      </p>
                      <details class="compute-disclosure">
                        <summary>{{ t("compute.aboutSharedFiles") }}</summary>
                        <p class="compute-field__hint" v-html="t('compute.sharedFilesDetail')"></p>
                      </details>
                    </div>
                    <details
                      class="compute-disclosure backends-certificate"
                      :open="form.ca_cert ? true : undefined"
                    >
                      <summary>
                        <i class="fa-solid fa-shield-halved" aria-hidden="true"></i>
                        {{ t("compute.privateTls") }}
                        <span class="backends-optional">{{ t("compute.optional") }}</span>
                      </summary>
                      <label class="compute-field">
                        <span class="compute-field__label">{{ t("compute.caCert") }}</span>
                        <span class="compute-field__hint">{{ t("compute.caCertHint") }}</span>
                        <el-input
                          v-model="form.ca_cert"
                          v-bind="NO_AUTOFILL"
                          type="textarea"
                          :rows="4"
                          placeholder="-----BEGIN CERTIFICATE-----"
                        />
                      </label>
                    </details>
                  </div>
                </div>
                <div class="backends-add__footer">
                  <p class="compute-field__hint">{{ t("compute.changeExistingHint") }}</p>
                  <el-button v-if="backends.length" @click="onCancelAdd">{{
                    t("common.cancel")
                  }}</el-button>
                  <el-button
                    type="primary"
                    native-type="submit"
                    :loading="adding"
                    :disabled="!canAdd"
                    ><i class="fa-solid fa-plus" aria-hidden="true"></i>
                    {{ t("compute.addWorkerAction") }}</el-button
                  >
                </div>
              </form>
            </el-collapse-transition>
          </div>
        </ComputeCard>
      </div>

      <div class="backends-group" role="group" aria-labelledby="backends-group-exchange">
        <p id="backends-group-exchange" class="backends-group__label">
          {{ t("compute.dataExchange") }}
        </p>
        <ExchangeStoreCard />
      </div>
    </template>

    <div v-else class="backends-locked">
      <i class="fa-solid fa-lock" aria-hidden="true"></i>
      <h3>{{ t("compute.adminLockedTitle") }}</h3>
      <p>{{ t("compute.adminLockedBody") }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { ElMessage, ElMessageBox } from "element-plus";
import { useAuthStore } from "../../stores/auth-store";
import { NO_AUTOFILL } from "../../utils/noAutofill";
import BackendHandshakeStatus from "../../components/settings/BackendHandshakeStatus.vue";
import WorkerPoolCard from "../../components/settings/WorkerPoolCard.vue";
import { handshakeStatus, type StatusSummary } from "../../components/settings/handshakeStatus";
import ComputeCard from "./ComputeCard.vue";
import ExchangeStoreCard from "./ExchangeStoreCard.vue";
import {
  backendInputFrom,
  emptyBackendForm,
  plainHttpOffLoopback,
  serverFilesLabel,
  useComputeBackends,
  workersSummary,
} from "./useComputeBackends";

const isAdmin = computed(() => useAuthStore().isAdmin);
const { t } = useI18n();

const { backends, loading, loadError, adding, busy, verdicts, load, add, remove, handshake } =
  useComputeBackends();

const poolSummary = ref<StatusSummary | null>(null);
const summary = computed(() => workersSummary(backends.value, verdicts.value));
const rowStatus = (id: string) => handshakeStatus(verdicts.value[id]);

const openRows = reactive<Record<string, boolean>>({});
const rowDetailsId = (id: string) => `backend-details-${id.replace(/[^\w-]/g, "-")}`;
const toggleRow = (id: string) => {
  openRows[id] = !openRows[id];
};
const onRowHeaderClick = (id: string, event: MouseEvent) => {
  if ((event.target as HTMLElement).closest("button")) return;
  if (window.getSelection()?.toString()) return;
  toggleRow(id);
};

const addOpen = ref(false);
const form = reactive(emptyBackendForm());
const canAdd = computed(() => form.name !== "" && form.url !== "" && form.token !== "");
const plainHttp = computed(() => plainHttpOffLoopback(form.url));

const onAdd = async () => {
  if (!canAdd.value || adding.value) return;
  try {
    const row = await add(backendInputFrom(form));
    Object.assign(form, emptyBackendForm());
    addOpen.value = false;
    openRows[row.id] = true;
    ElMessage.success(t("compute.added", { id: row.id }));
  } catch (error) {
    ElMessage.error((error as Error).message);
  }
};

const onCancelAdd = () => {
  Object.assign(form, emptyBackendForm());
  addOpen.value = false;
};

const onRemove = async (id: string) => {
  try {
    await ElMessageBox.confirm(
      t("compute.removeConfirmBody", { id }),
      t("compute.removeConfirmTitle"),
      {
        confirmButtonText: t("compute.removeOk"),
        cancelButtonText: t("compute.keep"),
        type: "warning",
      },
    );
  } catch {
    return;
  }
  try {
    await remove(id);
    delete openRows[id];
    if (!backends.value.length) addOpen.value = true;
    ElMessage.success(t("compute.removed", { id }));
  } catch (error) {
    ElMessage.error((error as Error).message);
  }
};

const onHandshake = async (id: string) => {
  try {
    await handshake(id);
    openRows[id] = true;
  } catch (error) {
    ElMessage.error((error as Error).message);
  }
};

watch(
  isAdmin,
  async (allowed) => {
    if (!allowed) return;
    await load();
    if (!backends.value.length && !loadError.value) addOpen.value = true;
  },
  { immediate: true },
);
</script>

<style scoped src="./computeSettings.css"></style>
<style scoped>
.backends-container {
  container: compute-backends / inline-size;
  width: 100%;
  max-width: 1180px;
  margin: 0 auto;
  padding: var(--spacing-6);
  display: grid;
  gap: var(--spacing-5);
}
.backends-heading {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
}
.backends-heading__icon {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border-radius: var(--border-radius-lg);
  background: var(--color-accent-subtle);
  color: var(--color-accent-dark);
  font-size: 20px;
}
.backends-heading .page-title {
  margin: 0 0 var(--spacing-1);
}
.backends-heading .page-description {
  margin: 0;
}
.backends-group {
  display: grid;
  gap: var(--spacing-4);
  min-width: 0;
}
.backends-group__label {
  margin: 0;
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--color-text-tertiary);
}
/* The shared card CSS stretches number inputs for forms; the pool's size stepper stays compact. */
.default-worker :deep(.pool-size-row .el-input-number) {
  width: 120px;
}
.default-worker :deep(.pool-size-row .el-input-number .el-input__inner) {
  text-align: center;
}
.backends-count {
  flex-shrink: 0;
  padding: var(--spacing-1) var(--spacing-2);
  border: 1px solid var(--color-border-primary);
  border-radius: var(--border-radius-full);
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
  background: var(--color-background-primary);
}
.backends-banner {
  display: flex;
  gap: var(--spacing-2);
  padding: var(--spacing-3);
  border-radius: var(--border-radius-md);
  background: var(--color-danger-light);
  color: var(--color-danger-dark);
  margin-bottom: var(--spacing-3);
}
.backends-loading {
  color: var(--color-text-secondary);
  margin: 0;
}
.backends-list {
  display: grid;
  gap: var(--spacing-3);
  list-style: none;
  margin: 0;
  padding: 0;
}
.backend-worker {
  min-width: 0;
}
.backend-worker + .backend-worker {
  padding-top: var(--spacing-3);
  border-top: 1px solid var(--color-border-primary);
}
.backend-worker__header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--spacing-3);
  cursor: pointer;
}
.backend-worker__toggle {
  appearance: none;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: var(--border-radius-sm);
  background: none;
  color: var(--color-text-tertiary);
  cursor: pointer;
}
.backend-worker__toggle i {
  font-size: var(--font-size-xs);
  transition: transform var(--transition-fast);
}
.backend-worker.is-open .backend-worker__toggle i {
  transform: rotate(90deg);
}
.backend-worker__header:hover .backend-worker__toggle,
.backend-worker__toggle:focus-visible {
  color: var(--color-accent-dark);
  background: var(--color-background-hover);
}
.backend-worker__toggle:focus-visible {
  outline: 2px solid var(--color-border-focus);
  outline-offset: 1px;
}
.backend-worker__identity {
  flex: 1;
  min-width: min(100%, 220px);
}
.backend-worker__details {
  padding: var(--spacing-3) 0 0 calc(24px + var(--spacing-3));
}
.backend-worker__facts {
  margin: 0 0 var(--spacing-3);
  font-size: var(--font-size-sm);
}
.backend-worker__facts > div {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-2);
}
.backend-worker__facts dt {
  color: var(--color-text-tertiary);
}
.backend-worker__facts dd {
  margin: 0;
  color: var(--color-text-primary);
  font-weight: var(--font-weight-medium);
}
.backend-worker__name {
  margin: 0 0 var(--spacing-1);
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-semibold);
  overflow-wrap: anywhere;
}
.backends-url {
  font-family: var(--font-family-mono);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  overflow-wrap: anywhere;
}
.backends-actions {
  display: flex;
  gap: var(--spacing-2);
}
.backends-actions .el-button + .el-button {
  margin-left: 0;
}
.backends-empty {
  display: grid;
  justify-items: center;
  gap: var(--spacing-2);
  padding: var(--spacing-5);
  text-align: center;
  color: var(--color-text-secondary);
}
.backends-empty > i {
  font-size: 24px;
  color: var(--color-accent-dark);
}
.backends-empty__title {
  font-weight: var(--font-weight-medium);
  color: var(--color-text-primary);
}
.backends-empty p {
  margin: 0;
  font-size: var(--font-size-sm);
}
.backends-add {
  margin-top: var(--spacing-5);
  border: 1px dashed var(--color-border-primary);
  border-radius: var(--border-radius-lg);
  overflow: hidden;
}
.backends-add.is-open {
  border-style: solid;
}
.backends-add__toggle {
  appearance: none;
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
  width: 100%;
  margin: 0;
  padding: var(--spacing-3) var(--spacing-4);
  border: 0;
  background: none;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: background-color var(--transition-fast);
}
.backends-add__toggle:hover {
  background: var(--color-background-hover);
}
.backends-add__toggle:focus-visible {
  outline: 2px solid var(--color-border-focus);
  outline-offset: -2px;
}
.backends-add.is-open .backends-add__toggle {
  background: var(--color-background-secondary);
  border-bottom: 1px solid var(--color-border-light);
}
.backends-add__intro {
  display: grid;
  gap: 2px;
  flex: 1;
  min-width: 0;
}
.backends-add__title {
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}
.backends-add__hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}
.backends-add__chevron {
  flex-shrink: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-tertiary);
  transform: rotate(-90deg);
  transition: transform var(--transition-fast);
}
.backends-add.is-open .backends-add__chevron {
  transform: none;
}
.backends-add__body {
  padding: var(--spacing-4);
}
.backends-add__footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: var(--spacing-3);
  padding: var(--spacing-3) var(--spacing-4);
  border-top: 1px solid var(--color-border-light);
}
.backends-add__footer > p {
  flex: 1;
  margin: 0;
}
.backends-add__footer .el-button + .el-button {
  margin-left: 0;
}
.backends-add__fields {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.3fr) minmax(0, 1fr);
  gap: var(--spacing-4);
  align-items: start;
}
.backends-options {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--spacing-5);
  margin-top: var(--spacing-5);
  padding-top: var(--spacing-4);
  border-top: 1px solid var(--color-border-light);
}
.backends-option,
.backends-certificate {
  min-width: 0;
}
.backends-option > p {
  margin: var(--spacing-1) 0;
}
.backends-option .el-checkbox {
  height: auto;
  white-space: normal;
}
.backends-certificate summary {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  list-style: none;
}
.backends-certificate summary::-webkit-details-marker {
  display: none;
}
.backends-certificate summary::before {
  content: "›";
  font-size: 18px;
  line-height: 1;
  transition: transform 0.15s;
}
.backends-certificate[open] summary::before {
  transform: rotate(90deg);
}
.backends-certificate .compute-field {
  margin-top: var(--spacing-3);
}
.backends-optional {
  margin-left: auto;
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  font-weight: normal;
}
.backends-field__warning {
  color: var(--color-warning-dark);
}
.backends-locked {
  text-align: center;
  padding: var(--spacing-8);
  color: var(--color-text-secondary);
}
.backends-locked i {
  font-size: 2em;
  opacity: 0.4;
}
@media (max-width: 760px) {
  .backends-container {
    padding: var(--spacing-4);
  }
}
@container compute-backends (max-width: 700px) {
  .backends-add__fields,
  .backends-options {
    grid-template-columns: 1fr;
  }
  .backends-heading {
    align-items: flex-start;
  }
}
</style>
