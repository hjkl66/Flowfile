<template>
  <el-dropdown-item divided @click="showReference = true">
    <i class="fa-solid fa-circle-question"></i>
    {{ t("nodeDesigner.help") }}
  </el-dropdown-item>

  <Teleport to="body">
    <ComponentReferenceModal :show="showReference" @close="showReference = false" />
  </Teleport>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";
import { ref } from "vue";
import ComponentReferenceModal from "../ComponentReferenceModal.vue";

const { t } = useI18n();

const showReference = ref(false);
</script>
