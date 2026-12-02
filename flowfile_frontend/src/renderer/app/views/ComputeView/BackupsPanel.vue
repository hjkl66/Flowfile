<template>
  <div class="backups-container">
    <div class="mb-3">
      <h2 class="page-title">{{ t("compute.backupsTitle") }}</h2>
      <p class="page-description">
        {{ t("compute.backupsDesc") }}
      </p>
    </div>

    <DbBackupsCard v-if="isAdmin" />

    <div v-else class="backups-locked">
      <i class="fa-solid fa-lock"></i>
      <h3>{{ t("compute.adminSetting") }}</h3>
      <p>
        {{ t("compute.backupsLockedDesc") }}
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import DbBackupsCard from "../../components/settings/DbBackupsCard.vue";
import { useAuthStore } from "../../stores/auth-store";

const { t } = useI18n();
const isAdmin = computed(() => useAuthStore().isAdmin);
</script>

<style scoped>
.backups-container {
  max-width: 1320px;
  margin: 0 auto;
  padding: var(--spacing-5);
}

.backups-locked {
  text-align: center;
  padding: var(--spacing-8) var(--spacing-4);
  color: var(--color-text-secondary);
}

.backups-locked i {
  font-size: 2em;
  opacity: 0.4;
}
</style>
