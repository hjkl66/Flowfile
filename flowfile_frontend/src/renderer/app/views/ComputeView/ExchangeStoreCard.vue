<template>
  <ComputeCard
    card-id="exchange-store"
    :title="t('compute.exchangeTitle')"
    icon="fa-solid fa-arrow-right-arrow-left"
    class="exchange-card"
    data-testid="exchange-store-card"
  >
    <template #description>{{ t("compute.exchangeDesc") }}</template>
    <template #meta="{ open }">
      <span
        v-if="!open && statusSummary"
        :class="['compute-chip', `compute-chip--${statusSummary.tone}`]"
        data-testid="exchange-store-summary"
        >{{ statusSummary.label }}</span
      >
    </template>
    <div v-if="loadError" class="exchange-card__banner">
      <i class="fa-solid fa-circle-exclamation"></i>
      <span>{{ loadError }}</span>
    </div>

    <p v-if="loading && !state" class="exchange-card__loading">
      {{ t("compute.exchangeLoading") }}
    </p>

    <div
      v-if="state"
      class="exchange-card__status"
      :class="`exchange-card__status--${statusTone}`"
      data-testid="exchange-store-status"
    >
      <i
        :class="
          state.source === 'none'
            ? 'fa-regular fa-circle'
            : statusTone === 'warning'
              ? 'fa-solid fa-triangle-exclamation'
              : 'fa-solid fa-circle-check'
        "
        aria-hidden="true"
      ></i>
      <div>
        <template v-if="state.source === 'none'">
          <strong>{{ t("compute.exchangeNotConfigured") }}</strong>
          <p>{{ t("compute.exchangeNotConfiguredBody") }}</p>
        </template>
        <template v-else-if="!state.connection">
          <strong>{{ t("compute.exchangeConnRequired") }}</strong>
          <p>
            <span v-html="t('compute.exchangeConnRequiredBody', { uri: state.uri })"></span>
            <span
              v-if="state.source === 'env'"
              v-html="t('compute.exchangeConnRequiredEnvSet')"
            ></span>
          </p>
        </template>
        <template v-else>
          <strong>{{
            state.maxRowsError
              ? t("compute.exchangeMaxRowsAttention")
              : t("compute.exchangeConfigured")
          }}</strong>
          <p>
            <span
              v-html="
                t('compute.exchangeConfiguredBody', {
                  uri: state.uri,
                  connection: state.connection,
                })
              "
            ></span
            ><span
              v-if="state.maxRows !== null"
              v-html="t('compute.exchangeConfiguredRows', { rows: state.maxRows })"
            ></span
            ><span v-if="state.source === 'env'" v-html="t('compute.exchangeFromEnv')"></span>.
          </p>
        </template>
      </div>
    </div>

    <p v-if="state?.envOverride" class="exchange-card__warning" data-testid="exchange-store-env">
      <i class="fa-solid fa-triangle-exclamation"></i>
      <span v-html="t('compute.exchangeEnvOverride')"></span>
    </p>

    <div v-if="state" class="exchange-card__fields">
      <label class="compute-field">
        <span class="compute-field__label">{{ t("compute.s3Prefix") }}</span>
        <el-input
          v-model="form.uri"
          v-bind="NO_AUTOFILL"
          placeholder="s3://bucket/flowfile"
          data-testid="exchange-store-uri"
        />
      </label>
      <label class="compute-field">
        <span class="compute-field__label">{{ t("compute.connection") }}</span>
        <el-select
          v-model="form.connection"
          filterable
          clearable
          value-on-clear=""
          :placeholder="t('compute.connectionPlaceholder')"
          data-testid="exchange-store-connection"
        >
          <el-option v-for="name in state.connections" :key="name" :label="name" :value="name" />
        </el-select>
        <span v-if="!state.connections.length" class="compute-field__hint">
          {{ t("compute.noS3Connection") }}
        </span>
      </label>
      <label class="compute-field">
        <span class="compute-field__label">{{ t("compute.rowLimit") }}</span>
        <el-input-number
          v-model="form.maxRows"
          :min="0"
          :controls="false"
          :placeholder="t('compute.rowLimitPlaceholder')"
          data-testid="exchange-store-max-rows"
        />
        <span class="compute-field__hint">{{ t("compute.rowLimitHint") }}</span>
        <span
          v-if="state.maxRowsError"
          class="exchange-field__error"
          data-testid="exchange-store-max-rows-error"
        >
          <i class="fa-solid fa-triangle-exclamation"></i>
          {{ state.maxRowsError }}{{ t("compute.rowLimitErrorSuffix") }}
        </span>
      </label>
    </div>
    <template v-if="state" #footer>
      <el-button
        type="primary"
        size="small"
        :loading="saving"
        :disabled="!canSave"
        data-testid="exchange-store-save"
        @click="onSave"
      >
        {{ t("compute.saveExchange") }}
      </el-button>
      <el-button
        v-if="state.saved.uri"
        size="small"
        plain
        :loading="saving"
        data-testid="exchange-store-clear"
        @click="onClear"
      >
        {{ t("compute.clearExchange") }}
      </el-button>
    </template>
  </ComputeCard>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, watch } from "vue";
import { ElMessage } from "element-plus";
import { useI18n } from "vue-i18n";
import { NO_AUTOFILL } from "../../utils/noAutofill";
import ComputeCard from "./ComputeCard.vue";
import { useExchangeStore } from "./useExchangeStore";
import type { StatusSummary } from "../../components/settings/handshakeStatus";

const { t } = useI18n();
const { state, loading, loadError, saving, load, save, clear } = useExchangeStore();

const statusTone = computed(() => {
  if (!state.value || state.value.source === "none") return "neutral";
  return !state.value.connection || state.value.maxRowsError ? "warning" : "success";
});

const statusSummary = computed<StatusSummary | null>(() => {
  if (!state.value) return null;
  if (state.value.source === "none")
    return { tone: "neutral", label: t("compute.summaryNotConfigured") };
  if (!state.value.connection) return { tone: "warning", label: t("compute.summaryConnRequired") };
  if (state.value.maxRowsError)
    return { tone: "warning", label: t("compute.exchangeMaxRowsAttention") };
  return { tone: "success", label: t("compute.summaryConfigured") };
});

const form = reactive<{ uri: string; connection: string; maxRows: number | undefined }>({
  uri: "",
  connection: "",
  maxRows: undefined,
});

watch(state, (next) => {
  if (!next) return;
  form.uri = next.saved.uri ?? "";
  form.connection = next.saved.connection ?? "";
  form.maxRows = next.saved.maxRows ?? undefined;
});

const canSave = computed(() => form.uri.trim() !== "" && !!form.connection);

const onSave = async () => {
  if (!canSave.value) return;
  try {
    const next = await save({
      uri: form.uri.trim(),
      connection: form.connection,
      maxRows: form.maxRows ?? null,
    });
    ElMessage.success(
      next.envOverride ? t("compute.exchangeSavedEnvPinned") : t("compute.exchangeSaved"),
    );
  } catch (error) {
    ElMessage.error((error as Error).message);
  }
};

const onClear = async () => {
  try {
    await clear();
    ElMessage.success(t("compute.exchangeCleared"));
  } catch (error) {
    ElMessage.error((error as Error).message);
  }
};

onMounted(() => {
  void load();
});
</script>

<style scoped src="./computeSettings.css"></style>
<style scoped>
.exchange-card__banner,
.exchange-card__warning {
  display: flex;
  align-items: flex-start;
  gap: var(--spacing-2);
  padding: var(--spacing-3);
  border-radius: var(--border-radius-md);
  font-size: var(--font-size-sm);
  line-height: var(--line-height-normal);
}
.exchange-card__banner {
  background: var(--color-danger-light);
  color: var(--color-danger-dark);
}
.exchange-card__warning {
  margin: var(--spacing-3) 0 0;
  background: var(--color-warning-light);
  color: var(--color-warning-dark);
}
.exchange-card__banner i,
.exchange-card__warning i,
.exchange-card__status > i {
  margin-top: 3px;
  flex-shrink: 0;
}
.exchange-card__loading {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}
.exchange-card__status {
  display: flex;
  gap: var(--spacing-3);
  padding: var(--spacing-3) var(--spacing-4);
  border: 1px solid var(--color-border-light);
  border-radius: var(--border-radius-md);
  background: var(--color-background-secondary);
  font-size: var(--font-size-sm);
}
.exchange-card__status > div {
  min-width: 0;
}
.exchange-card__status strong {
  font-weight: var(--font-weight-medium);
}
.exchange-card__status p {
  color: var(--color-text-secondary);
  margin: var(--spacing-1) 0 0;
  line-height: var(--line-height-normal);
  overflow-wrap: anywhere;
}
.exchange-card__status--neutral {
  color: var(--color-text-secondary);
}
.exchange-card__status--success {
  color: var(--color-success-dark);
  border-left: 3px solid var(--color-success);
}
.exchange-card__status--warning {
  color: var(--color-warning-dark);
  border-left: 3px solid var(--color-warning);
}
.exchange-card__fields {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) minmax(140px, 0.6fr);
  align-items: start;
  gap: var(--spacing-4);
  margin-top: var(--spacing-4);
}
.exchange-field__error {
  font-size: var(--font-size-xs);
  line-height: var(--line-height-normal);
  color: var(--color-warning-dark);
}
.compute-card__footer .el-button + .el-button {
  margin-left: 0;
}
@container compute-backends (max-width: 700px) {
  .exchange-card__fields {
    grid-template-columns: 1fr;
  }
}
</style>
