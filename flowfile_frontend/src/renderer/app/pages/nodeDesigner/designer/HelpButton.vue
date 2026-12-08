<template>
  <button class="btn btn-secondary" @click="showReference = true">
    <i class="fa-solid fa-circle-question"></i>
    {{ t("nodeDesigner.help") }}
  </button>

  <Teleport to="body">
    <ComponentReferenceModal :show="showReference" @close="showReference = false" />
  </Teleport>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import ComponentReferenceModal from "../ComponentReferenceModal.vue";

const { t } = useI18n();
const showReference = ref(false);
</script>
