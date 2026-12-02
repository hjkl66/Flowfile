<template>
  <div class="namespace-detail">
    <button class="back-btn" @click="emit('close')">
      <i class="fa-solid fa-arrow-left"></i> {{ t("common.back") }}
    </button>

    <div class="detail-header">
      <div class="header-main">
        <div class="header-title">
          <i class="fa-solid fa-box-archive header-icon"></i>
          <h2>{{ namespaceLabel(namespace.name) }}</h2>
          <SharedBadge :access="namespace.access" />
        </div>
        <p v-if="namespace.description" class="description">{{ namespace.description }}</p>
      </div>
      <div v-if="canManage(namespace)" class="header-actions">
        <button
          class="btn btn-danger btn-sm"
          data-testid="catalog-delete"
          :disabled="!!deleteBlocked || deleting"
          :title="deleteBlocked ?? t('nsDetail.deleteCatalog')"
          @click="deleteCatalog"
        >
          <i class="fa-solid fa-trash"></i>
          {{ t("common.delete") }}
        </button>
      </div>
    </div>

    <div class="section-header">
      <h3 class="section-title">{{ t("nsDetail.storage") }}</h3>
      <button
        v-if="canChangeStorage(namespace)"
        class="btn btn-secondary btn-sm"
        data-testid="catalog-edit-storage"
        :disabled="!!storageLocked"
        :title="storageLocked ?? 'Edit storage'"
        @click="showStorageEditor = true"
      >
        <i class="fa-solid fa-pen"></i>
        {{ t("nsDetail.editStorage") }}
      </button>
    </div>

    <div class="meta-grid">
      <div class="meta-card">
        <span class="meta-label">{{ t("nsDetail.backend") }}</span>
        <span class="meta-value">
          <i :class="isCloud ? providerIcon : 'fa-solid fa-hard-drive'"></i>
          {{ isCloud ? "Object storage" : "Local" }}
        </span>
      </div>

      <template v-if="isCloud">
        <div class="meta-card">
          <span class="meta-label">{{ t("nsDetail.storageUri") }}</span>
          <span class="meta-value mono">{{ namespace.storage_uri }}</span>
        </div>
        <div class="meta-card">
          <span class="meta-label">{{ t("nsDetail.connection") }}</span>
          <span class="meta-value">{{ namespace.storage_connection_name || "--" }}</span>
        </div>
        <template v-if="connection">
          <div class="meta-card">
            <span class="meta-label">{{ t("nsDetail.provider") }}</span>
            <span class="meta-value">{{ getStorageTypeLabel(connection.storageType) }}</span>
          </div>
          <div class="meta-card">
            <span class="meta-label">{{ t("nsDetail.authMethod") }}</span>
            <span class="meta-value">{{ getAuthMethodLabel(connection.authMethod) }}</span>
          </div>
          <div v-if="location" class="meta-card">
            <span class="meta-label">{{ location.label }}</span>
            <span class="meta-value">{{ location.value }}</span>
          </div>
          <div v-if="connection.endpointUrl" class="meta-card">
            <span class="meta-label">{{ t("nsDetail.endpoint") }}</span>
            <span class="meta-value mono">{{ connection.endpointUrl }}</span>
          </div>
          <div class="meta-card">
            <span class="meta-label">{{ t("nsDetail.sslVerification") }}</span>
            <span class="meta-value">{{
              connection.verifySsl ? t("common.enabled") : t("common.disabled")
            }}</span>
          </div>
        </template>
      </template>
    </div>

    <p v-if="!isCloud" class="storage-hint">
      {{ t("nsDetail.localHint") }}
    </p>
    <p v-else-if="loadingConnection" class="storage-hint">
      <i class="fa-solid fa-spinner fa-spin"></i> {{ t("nsDetail.loadingConnection") }}
    </p>
    <p v-else-if="!connection" class="storage-hint muted">
      {{ t("nsDetail.connectionUnavailable") }}
    </p>
    <p v-if="storageLocked && canChangeStorage(namespace)" class="storage-hint muted">
      {{ storageLocked }}
    </p>

    <EditCatalogStorageModal
      :visible="showStorageEditor"
      :catalog="namespace"
      @close="showStorageEditor = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import type { NamespaceTree } from "../../types/catalog.types";
import { CatalogApi } from "../../api/catalog.api";
import { useCatalogStore } from "../../stores/catalog-store";
import { useResourceSharing } from "../../composables/useResourceSharing";
import SharedBadge from "../../components/sharing/SharedBadge.vue";
import { namespaceLabel } from "../../utils/namespaceLabels";
import EditCatalogStorageModal from "./EditCatalogStorageModal.vue";
import { deleteBlockedReason, storageLockedReason } from "./catalogStorageEdit";
import { fetchCloudStorageConnectionsInterfaces } from "../CloudConnectionView/api";
import {
  getStorageTypeLabel,
  getAuthMethodLabel,
} from "../CloudConnectionView/cloudConnectionFormatters";
import type { FullCloudStorageConnectionInterface } from "../CloudConnectionView/CloudConnectionTypes";
import { useI18n } from "vue-i18n";

const { t } = useI18n();

const props = defineProps<{ namespace: NamespaceTree }>();
const emit = defineEmits(["close"]);

const catalogStore = useCatalogStore();
// Storage is the owner's (or an admin's) to change, as core refuses a manage-grantee
const { canManage, canManageGrants: canChangeStorage } = useResourceSharing();

const isCloud = computed(() => !!props.namespace.storage_uri);
const connection = ref<FullCloudStorageConnectionInterface | null>(null);
const loadingConnection = ref(false);
const showStorageEditor = ref(false);
const deleting = ref(false);

const storageLocked = computed(() => storageLockedReason(props.namespace));
const deleteBlocked = computed(() => deleteBlockedReason(props.namespace));

async function deleteCatalog() {
  if (deleteBlocked.value) return;
  const catalog = props.namespace;
  const schemas = catalog.children.map((s) => `"${s.name}"`).join(", ");
  try {
    await ElMessageBox.confirm(
      t("catalogToasts.deleteCatalogBody", {
        name: catalog.name,
        schemas: schemas ? t("catalogToasts.deleteCatalogSchemas", { list: schemas }) : "",
      }),
      t("catalogToasts.deleteCatalogTitle"),
      {
        confirmButtonText: t("common.delete"),
        cancelButtonText: t("common.cancel"),
        type: "warning",
      },
    );
  } catch {
    return;
  }
  deleting.value = true;
  try {
    for (const schema of catalog.children) await CatalogApi.deleteNamespace(schema.id);
    await CatalogApi.deleteNamespace(catalog.id);
    catalogStore.clearNamespaceSelection();
    ElMessage.success(`Deleted ${catalog.name}`);
    emit("close");
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail ?? "Could not delete the catalog");
  } finally {
    await Promise.all([catalogStore.loadTree(), catalogStore.loadStats()]);
    if (catalogStore.selectedNamespaceId !== null) {
      catalogStore.selectedNamespace = catalogStore.findNamespaceInTree(
        catalogStore.selectedNamespaceId,
      );
    }
    deleting.value = false;
  }
}

const providerIcon = computed(() => {
  switch (connection.value?.storageType) {
    case "s3":
      return "fa-brands fa-aws";
    case "adls":
      return "fa-brands fa-microsoft";
    case "gcs":
      return "fa-brands fa-google";
    default:
      return "fa-solid fa-cloud";
  }
});

const location = computed<{ label: string; value: string } | null>(() => {
  const c = connection.value;
  if (!c) return null;
  if (c.storageType === "s3" && c.awsRegion) return { label: "Region", value: c.awsRegion };
  if (c.storageType === "adls" && c.azureAccountName)
    return { label: "Account", value: c.azureAccountName };
  if (c.storageType === "gcs" && c.gcsProjectId) return { label: "Project", value: c.gcsProjectId };
  return null;
});

async function loadConnection() {
  connection.value = null;
  const name = props.namespace.storage_connection_name;
  if (!isCloud.value || !name) return;
  loadingConnection.value = true;
  try {
    const all = await fetchCloudStorageConnectionsInterfaces();
    connection.value = all.find((c) => c.connectionName === name) ?? null;
  } catch {
    connection.value = null;
  } finally {
    loadingConnection.value = false;
  }
}

watch(() => [props.namespace.id, props.namespace.storage_connection_name], loadConnection);
onMounted(loadConnection);
</script>

<style scoped>
.namespace-detail {
  max-width: 1000px;
  margin: 0 auto;
}

.detail-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: var(--spacing-6);
}

.header-title {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
}

.header-icon {
  font-size: 20px;
  color: var(--color-primary);
}

.header-title h2 {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-semibold);
}

.description {
  margin: var(--spacing-2) 0 0 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.header-actions {
  display: flex;
  gap: var(--spacing-2);
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--spacing-3);
}

.section-title {
  margin: 0;
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.meta-value i {
  margin-right: 6px;
  color: var(--color-text-muted);
}

.storage-hint {
  margin: var(--spacing-3) 0 0;
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
}

.storage-hint.muted {
  color: var(--color-text-muted);
}
</style>
