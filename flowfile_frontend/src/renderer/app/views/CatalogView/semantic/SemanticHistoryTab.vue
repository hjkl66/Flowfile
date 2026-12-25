<template>
  <div class="stack">
    <div class="picker">
      <el-select
        v-model="subject"
        filterable
        :placeholder="t('semanticHistory.pickPlaceholder')"
        @change="load"
      >
        <el-option-group v-for="group in options" :key="group.labelKey" :label="t(group.labelKey)">
          <el-option v-for="o in group.items" :key="o.value" :label="o.label" :value="o.value" />
        </el-option-group>
      </el-select>
    </div>

    <p v-if="!subject" class="hint">{{ t("semanticHistory.pickHint") }}</p>
    <p v-else-if="loading" class="hint">{{ t("semanticHistory.loading") }}</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="events.length === 0" class="hint">{{ t("semanticHistory.empty") }}</p>

    <ol v-else class="timeline">
      <li v-for="event in events" :key="event.id" class="event">
        <span class="dot"></span>
        <div class="event-body">
          <div class="event-line">
            <strong>{{ eventLabel(event.type) }}</strong>
            <span v-if="event.attribute" class="attr">{{ attributeLabel(event.attribute) }}</span>
            <span class="actor">by {{ event.actor_name ?? event.actor }}</span>
            <span v-if="event.stated_by" class="actor"
              >· stated by {{ statedBy(event.stated_by) }}</span
            >
            <time class="when">{{ new Date(event.ts).toLocaleString() }}</time>
          </div>
          <p v-if="event.value !== null && event.value !== undefined" class="event-value">
            {{ displayValue(event.attribute ?? "", event.value) }}
          </p>
          <p v-if="event.comment" class="note event-comment">{{ event.comment }}</p>
        </div>
      </li>
    </ol>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { SemanticModelApi } from "../../../api/semanticModel.api";
import { errorText, type SemanticEvent, type SemanticModel } from "../../../types/semantic.types";
import { attributeLabel, displayValue, statedBy } from "./semanticFormat";

const { t } = useI18n();
const props = defineProps<{ model: SemanticModel }>();
const subject = ref("");
const events = ref<SemanticEvent[]>([]);
const loading = ref(false);
const error = ref("");

const EVENT_LABEL_KEYS: Record<string, string> = {
  proposed: "semanticHistory.evProposed",
  accepted: "semanticHistory.evAccepted",
  rejected: "semanticHistory.evRejected",
  superseded: "semanticHistory.evSuperseded",
  retracted: "semanticHistory.evRetracted",
  staled: "semanticHistory.evStaled",
  stale: "semanticHistory.evStaled",
  reopened: "semanticHistory.evReopened",
};

const eventLabel = (type: string): string => {
  const key = EVENT_LABEL_KEYS[type];
  return key ? t(key) : type;
};

const options = computed(() => {
  const m = props.model;
  const opt = (label: string, value: string) => ({ label, value });
  const groups = [
    {
      labelKey: "semanticHistory.grpTables",
      items: m.tables.map((t) => opt(t.name, `dataset:${t.key}`)),
    },
    {
      labelKey: "semanticHistory.grpColumns",
      items: m.tables.flatMap((t) =>
        t.fields.map((f) => opt(`${t.name}.${f.name}`, `field:${t.key}/${f.name}`)),
      ),
    },
    {
      labelKey: "semanticHistory.grpMetrics",
      items: m.tables.flatMap((t) => t.metrics.map((x) => opt(`${t.name}: ${x.name}`, x.key))),
    },
    { labelKey: "semanticHistory.grpJoins", items: m.joins.map((j) => opt(j.name, j.key)) },
  ];
  return groups.filter((g) => g.items.length > 0);
});

async function load() {
  const picked = subject.value;
  loading.value = true;
  error.value = "";
  events.value = [];
  try {
    const found = await SemanticModelApi.getHistory(props.model.namespace_id, picked);
    if (picked === subject.value) events.value = found;
  } catch (e) {
    if (picked === subject.value) error.value = errorText(e, t("semanticHistory.loadFailed"));
  } finally {
    if (picked === subject.value) loading.value = false;
  }
}
</script>

<style scoped src="./semantic.css"></style>

<style scoped>
.picker .el-select {
  width: 360px;
  max-width: 100%;
}

.timeline {
  margin: 0;
  padding: 0 0 0 var(--spacing-3);
  list-style: none;
  border-left: 2px solid var(--color-border-light);
}

.event {
  position: relative;
  padding: 0 0 var(--spacing-4) var(--spacing-4);
}

.dot {
  position: absolute;
  left: -8px;
  top: 5px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--color-primary);
}

.event-line {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--spacing-2);
  font-size: var(--font-size-sm);
}

.attr,
.actor,
.when {
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.event-value {
  margin: var(--spacing-1) 0 0;
  font-size: var(--font-size-sm);
  word-break: break-word;
}

.event-comment {
  margin-top: var(--spacing-1);
  font-style: italic;
}
</style>
