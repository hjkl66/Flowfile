<template>
  <div class="cloud-connection-manager-container">
    <div class="mb-3">
      <h2 class="page-title">{{ t("cloud.title") }}</h2>
      <p class="description-text">
        {{ t("cloud.description") }}
      </p>
    </div>

    <div class="card mb-3">
      <div class="card-header">
        <h3 class="card-title">
          {{ t("cloud.yourConnections", { count: connectionInterfaces.length }) }}
        </h3>
        <button class="btn btn-primary" @click="showAddModal">
          <i class="fa-solid fa-plus"></i> {{ t("database.addConnection") }}
        </button>
      </div>
      <div class="card-content">
        <div
          v-if="hub.joined && hub.connection?.organisation_storage"
          class="info-box mb-3"
          data-testid="hub-organisation-storage"
        >
          <i class="fa-solid fa-tower-broadcast"></i>
          <div>
            <p><strong>Set by your hub</strong></p>
            <p>
              The organisation's storage at {{ hub.connection.organisation_storage }}; each run gets
              access from the hub.
            </p>
          </div>
        </div>

        <!-- Info box about connections -->
        <div class="info-box mb-3">
          <i class="fa-solid fa-info-circle"></i>
          <div>
            <p>
              <strong>{{ t("cloud.whatAre") }}</strong>
            </p>
            <p>
              {{ t("cloud.whatAreBody") }}
            </p>
          </div>
        </div>

        <!-- Loading state -->
        <div v-if="isLoading" class="loading-state">
          <div class="loading-spinner"></div>
          <p>{{ t("database.loading") }}</p>
        </div>

        <!-- Empty state -->
        <div v-else-if="connectionInterfaces.length === 0" class="empty-state">
          <i class="fa-solid fa-cloud"></i>
          <p>{{ t("cloud.empty") }}</p>
          <p class="hint-text">
            {{ t("cloud.emptyHint") }}
          </p>
        </div>

        <!-- List of connections -->
        <div v-else class="connections-list">
          <div
            v-for="connection in connectionInterfaces"
            :key="connection.connectionName"
            class="connection-item"
          >
            <div class="connection-info">
              <div class="connection-name">
                <i :class="getStorageIcon(connection.storageType)"></i>
                <span>{{ connection.connectionName }}</span>
                <span class="badge">{{ getStorageLabel(connection.storageType) }}</span>
                <span class="badge auth-badge">{{
                  getAuthMethodLabel(connection.authMethod)
                }}</span>
                <span v-if="connection.source === 'hub'" class="badge">From your hub</span>
              </div>
              <div class="connection-details">
                <span v-if="connection.storageType === 's3' && connection.awsRegion">
                  {{ t("cloud.region") }} {{ connection.awsRegion }}
                </span>
                <span v-else-if="connection.storageType === 'adls' && connection.azureAccountName">
                  {{ t("cloud.account") }} {{ connection.azureAccountName }}
                </span>
                <span v-if="connection.authMethod === 'aws-cli' && connection.awsProfile">
                  <span class="separator">•</span>
                  {{ t("cloud.profile") }} {{ connection.awsProfile }}
                </span>
                <span v-if="connection.endpointUrl">
                  <span class="separator">•</span>
                  {{ t("cloud.customEndpoint") }}
                </span>
                <span v-if="!connection.verifySsl">
                  <span class="separator">•</span>
                  {{ t("cloud.sslDisabled") }}
                </span>
              </div>
            </div>
            <div v-if="connection.source !== 'hub'" class="connection-actions">
              <button type="button" class="btn btn-secondary" @click="showEditModal(connection)">
                <i class="fa-solid fa-edit"></i>
                <span>{{ t("database.modify") }}</span>
              </button>
              <button
                v-if="connection.connectionName"
                type="button"
                class="btn btn-danger"
                @click="showDeleteModal(connection.connectionName)"
              >
                <i class="fa-solid fa-trash-alt"></i>
                <span>{{ t("common.delete") }}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Element Plus Modals -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEditing ? t('cloud.editTitle') : t('cloud.addTitle')"
      width="600px"
      :before-close="handleCloseDialog"
    >
      <div class="modal-description mb-3">
        <p>
          {{ t("cloud.formDescription") }}
        </p>
      </div>
      <CloudConnectionSettings
        :initial-connection="activeConnection"
        :is-submitting="isSubmitting"
        :is-editing="isEditing"
        @submit="handleFormSubmit"
        @cancel="dialogVisible = false"
      />
    </el-dialog>

    <el-dialog
      v-model="deleteDialogVisible"
      :title="t('database.deleteTitle')"
      width="400px"
      :before-close="handleCloseDeleteDialog"
    >
      <p>
        {{ t("database.deleteConfirmPrefix") }}
        <strong>{{ connectionToDelete }}</strong
        >{{ t("database.deleteConfirmSuffix") }}
      </p>
      <p class="warning-text">
        {{ t("database.deleteWarning") }}
      </p>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="deleteDialogVisible = false">{{ t("common.cancel") }}</el-button>
          <el-button type="danger" :loading="isDeleting" @click="handleDeleteConnection">
            {{ t("common.delete") }}
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script lang="ts" setup>
import { ref, onMounted } from "vue";
import { useI18n } from "vue-i18n";
import { ElDialog, ElButton, ElMessage } from "element-plus";
import {
  fetchCloudStorageConnectionsInterfaces,
  createCloudStorageConnectionApi,
  updateCloudStorageConnectionApi,
  deleteCloudStorageConnectionApi,
} from "./api";
import {
  FullCloudStorageConnectionInterface,
  FullCloudStorageConnection,
} from "./CloudConnectionTypes";
import CloudConnectionSettings from "./CloudConnectionSettings.vue";
import { useHubConnectionStore } from "../../stores/hub-connection-store";

// State
const connectionInterfaces = ref<FullCloudStorageConnectionInterface[]>([]);
const { t } = useI18n();
const isLoading = ref(true);
const dialogVisible = ref(false);
const deleteDialogVisible = ref(false);
const isEditing = ref(false);
const isSubmitting = ref(false);
const isDeleting = ref(false);
const connectionToDelete = ref("");
const activeConnection = ref<FullCloudStorageConnection | undefined>(undefined);

// Helper functions
const getStorageIcon = (storageType: string) => {
  switch (storageType) {
    case "s3":
      return "fa-brands fa-aws";
    case "adls":
      return "fa-brands fa-microsoft";
    default:
      return "fa-solid fa-cloud";
  }
};

const getStorageLabel = (storageType: string) => {
  switch (storageType) {
    case "s3":
      return "AWS S3";
    case "adls":
      return "Azure ADLS";
    default:
      return storageType.toUpperCase();
  }
};

const getAuthMethodLabel = (authMethod: string) => {
  switch (authMethod) {
    case "access_key":
      return "Access Key";
    case "iam_role":
      return "IAM Role";
    case "service_principal":
      return "Service Principal";
    case "managed_identity":
      return "Managed Identity";
    case "sas_token":
      return "SAS Token";
    case "aws-cli":
      return "AWS CLI";
    case "auto":
      return "Auto";
    default:
      return authMethod;
  }
};

const fetchConnections = async () => {
  isLoading.value = true;
  try {
    connectionInterfaces.value = await fetchCloudStorageConnectionsInterfaces();
  } catch (error) {
    console.error("Error fetching connections:", error);
    ElMessage.error(t("cloud.loadFailed"));
  } finally {
    isLoading.value = false;
  }
};

const showAddModal = () => {
  isEditing.value = false;
  activeConnection.value = undefined;
  dialogVisible.value = true;
};

const showEditModal = (connection: FullCloudStorageConnectionInterface) => {
  isEditing.value = true;
  activeConnection.value = {
    connectionName: connection.connectionName,
    storageType: connection.storageType,
    authMethod: connection.authMethod,

    // AWS fields
    awsRegion: connection.awsRegion || "",
    awsAccessKeyId: connection.awsAccessKeyId || "",
    awsSecretAccessKey: "", // Password is not returned from the API
    awsRoleArn: connection.awsRoleArn || "",
    awsAllowUnsafeHtml: connection.awsAllowUnsafeHtml,
    awsSessionToken: "", // Secret is not returned from the API
    awsProfile: connection.awsProfile || "",

    // Azure fields
    azureAccountName: connection.azureAccountName || "",
    azureAccountKey: "", // Password is not returned from the API
    azureTenantId: connection.azureTenantId || "",
    azureClientId: connection.azureClientId || "",
    azureClientSecret: "", // Password is not returned from the API

    // Common fields
    endpointUrl: connection.endpointUrl || "",
    verifySsl: connection.verifySsl,
  };
  dialogVisible.value = true;
};

const showDeleteModal = (connectionName: string) => {
  connectionToDelete.value = connectionName;
  deleteDialogVisible.value = true;
};

const handleFormSubmit = async (connection: FullCloudStorageConnection) => {
  isSubmitting.value = true;
  try {
    if (isEditing.value) {
      await updateCloudStorageConnectionApi(connection);
    } else {
      await createCloudStorageConnectionApi(connection);
    }
    await fetchConnections();
    dialogVisible.value = false;
    ElMessage.success(isEditing.value ? t("cloud.updated") : t("cloud.created"));
  } catch (error: any) {
    ElMessage.error(
      t("cloud.saveFailed", {
        action: isEditing.value ? t("cloud.actionUpdate") : t("cloud.actionCreate"),
        error: error.message || t("cloud.unknownError"),
      }),
    );
  } finally {
    isSubmitting.value = false;
  }
};

const handleDeleteConnection = async () => {
  if (!connectionToDelete.value) return;

  isDeleting.value = true;
  try {
    await deleteCloudStorageConnectionApi(connectionToDelete.value);
    await fetchConnections();
    deleteDialogVisible.value = false;
    ElMessage.success(t("cloud.deleted"));
  } catch (error) {
    ElMessage.error(t("cloud.deleteFailed"));
  } finally {
    isDeleting.value = false;
    connectionToDelete.value = "";
  }
};

const handleCloseDialog = (done: () => void) => {
  if (isSubmitting.value) return;
  done();
};

const handleCloseDeleteDialog = (done: () => void) => {
  if (isDeleting.value) return;
  done();
};

// A joined server shows the organisation's storage read-only, set by the hub.
const hub = useHubConnectionStore();

onMounted(() => {
  fetchConnections();
  void hub.load();
});
</script>

<style scoped>
.description-text {
  color: var(--color-text-secondary);
  margin-top: var(--spacing-2);
  font-size: var(--font-size-sm);
}

.info-box {
  display: flex;
  gap: var(--spacing-4);
  padding: var(--spacing-4);
  background-color: var(--color-background-muted);
  border-left: 4px solid var(--color-accent);
  border-radius: var(--border-radius-md);
}

.info-box i {
  color: var(--color-accent);
  font-size: var(--font-size-2xl);
  margin-top: var(--spacing-2);
}

.info-box p {
  margin: 0;
  margin-bottom: var(--spacing-2);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.info-box p:last-child {
  margin-bottom: 0;
}

.info-box p strong {
  color: var(--color-text-primary);
}

.modal-description {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.badge {
  background-color: var(--color-accent-subtle);
  color: var(--color-accent);
  border-radius: var(--border-radius-full);
  padding: var(--spacing-1) var(--spacing-3);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  margin-left: var(--spacing-2);
}

.auth-badge {
  background-color: var(--color-info-light);
  color: var(--color-info);
}

.connection-details {
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  margin-top: var(--spacing-1);
}

.separator {
  margin: 0 var(--spacing-2);
}

.hint-text {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-sm);
  margin-top: var(--spacing-2);
}

/* Cloud-specific styles */
.fa-brands {
  font-size: var(--font-size-xl);
}

.fa-aws {
  color: var(--color-brand-aws);
}

.fa-microsoft {
  color: var(--color-brand-microsoft);
}
</style>
