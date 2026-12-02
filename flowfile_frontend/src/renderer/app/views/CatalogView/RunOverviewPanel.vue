<template>
  <div class="run-overview">
    <h2>{{ t("catalogOverview.runHistory") }}</h2>
    <RunHistoryTable
      @view-run="$emit('viewRun', $event)"
      @view-flow="$emit('viewFlow', $event)"
      @view-schedule-runs="$emit('viewScheduleRuns', $event)"
      @open-snapshot="$emit('openSnapshot', $event)"
    />
  </div>
</template>

<script setup lang="ts">
import RunHistoryTable from "./RunHistoryTable.vue";
import { useI18n } from "vue-i18n";

const { t } = useI18n();

defineEmits(["viewRun", "viewFlow", "viewScheduleRuns", "openSnapshot"]);
</script>

<style scoped>
.run-overview {
  max-width: 1000px;
  margin: 0 auto;
}

.run-overview h2 {
  margin: 0 0 var(--spacing-5) 0;
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-primary);
}
</style>
