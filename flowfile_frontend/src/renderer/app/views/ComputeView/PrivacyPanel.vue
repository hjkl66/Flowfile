<template>
  <div class="privacy-container">
    <div class="mb-3">
      <h2 class="page-title">{{ t("compute.privacyTitle") }}</h2>
      <p class="page-description">
        {{ t("compute.privacyDesc") }}
      </p>
    </div>

    <TelemetryCard />
  </div>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";
import TelemetryCard from "../../components/settings/TelemetryCard.vue";

const { t } = useI18n();
</script>

<style scoped>
.privacy-container {
  max-width: 1320px;
  margin: 0 auto;
  padding: var(--spacing-5);
}
</style>
