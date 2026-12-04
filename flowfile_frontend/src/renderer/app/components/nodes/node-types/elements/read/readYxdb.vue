<template>
  <div class="parquet-table-settings">
    <div class="message">
      <h2>{{ t("readYxdb.readyTitle") }}</h2>
      <p>
        {{ t("readYxdb.readyBody") }}
      </p>
    </div>
  </div>
</template>

<script lang="ts" setup>
import { useI18n } from "vue-i18n";
import { InputYxdbTable } from "../../../baseNode/nodeInput";

const { t } = useI18n();

defineProps<{
  modelValue: InputYxdbTable;
}>();
</script>

<style scoped>
.parquet-table-settings {
  background: var(--color-background-secondary);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  max-width: 600px;
  margin: 20px auto;
  text-align: center;
}

.message h2 {
  font-size: 24px;
  color: #3498db;
  margin-bottom: 10px;
}

.message p {
  font-size: 16px;
  color: var(--color-text-primary);
}
</style>
