//flowfile_frontend/src/renderer/app/views/DatabaseView/DatabaseView.vue

<template>
  <div class="database-manager-container">
    <div class="mb-3">
      <h2 class="page-title">{{ t("database.title") }}</h2>
      <p class="description-text">
        {{ t("database.description") }}
      </p>
    </div>

    <div class="card mb-3">
      <div class="card-header">
        <h3 class="card-title">
          {{ t("database.yourConnections", { count: connectionInterfaces.length }) }}
        </h3>
        <button class="btn btn-primary" @click="showAddModal">
          <i class="fa-solid fa-plus"></i> {{ t("database.addConnection") }}
        </button>
      </div>
      <div class="card-content">
        <!-- Info box about connections -->
        <div class="info-box mb-3">
          <i class="fa-solid fa-info-circle"></i>
          <div>
            <p>
              <strong>{{ t("database.whatAre") }}</strong>
            </p>
            <p>
              {{ t("database.whatAreBody") }}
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
          <i class="fa-solid fa-database"></i>
          <p>{{ t("database.empty") }}</p>
          <p class="hint-text">
            {{ t("database.emptyHint") }}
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
                <i class="fa-solid fa-database"></i>
                <span>{{ connection.connectionName }}</span>
                <span class="badge">{{ connection.databaseType }}</span>
                <span
                  v-if="connection.databaseType === SNOWFLAKE && connection.authMethod"
                  class="method-label"
                  >{{ methodLabel(connection.authMethod) }}</span
                >
                <SharedBadge :access="connection.access" />
              </div>
              <div v-if="connection.databaseType === SNOWFLAKE" class="connection-details">
                <span>{{ snowflakeDatabaseLabel(connection.database) }}</span>
                <span class="separator">•</span>
                <span>{{ accountLabel(connection.host) }}</span>
                <span v-if="connection.username"> · {{ connection.username }}</span>
              </div>
              <div v-else class="connection-details">
                <span>{{
                  connection.database ? connection.database : t("database.noDatabase")
                }}</span>
                <span class="separator">•</span>
                <span>{{ connection.host ? connection.host : t("database.usingUrl") }}</span>
              </div>
            </div>
            <div class="connection-actions">
              <button
                type="button"
                class="btn btn-secondary"
                data-testid="db-connection-test"
                :disabled="!!testing[connection.connectionName]"
                @click="testConnection(connection)"
              >
                <i
                  :class="
                    testing[connection.connectionName]
                      ? 'fa-solid fa-spinner fa-spin'
                      : 'fa-solid fa-plug'
                  "
                ></i>
                <span>Test</span>
              </button>
              <button
                v-if="
                  isMultiUser &&
                  isOwned(connection) &&
                  connection.id != null &&
                  connection.authMethod !== 'oauth'
                "
                type="button"
                class="btn btn-secondary"
                @click="openShare(connection)"
              >
                <i class="fa-solid fa-share-nodes"></i>
                <span>{{ t("database.share") }}</span>
              </button>
              <button
                v-if="canManage(connection)"
                type="button"
                class="btn btn-secondary"
                @click="showEditModal(connection)"
              >
                <i class="fa-solid fa-edit"></i>
                <span>{{ t("database.modify") }}</span>
              </button>
              <button
                v-if="canManage(connection)"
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
      :title="isEditing ? t('database.editTitle') : t('database.addTitle')"
      width="500px"
      destroy-on-close
      :before-close="handleCloseDialog"
    >
      <div class="modal-description mb-3">
        <p>
          {{ t("database.formDescription") }}
        </p>
      </div>
      <DatabaseConnectionForm
        :initial-connection="activeConnection"
        :is-submitting="isSubmitting"
        :is-editing="isEditing"
        @submit="handleFormSubmit"
        @cancel="dialogVisible = false"
      />
    </el-dialog>

    <ShareDialog
      v-if="shareConnection && shareConnection.id != null"
      v-model="showShareDialog"
      resource-type="database_connection"
      :resource-id="shareConnection.id"
      :resource-name="shareConnection.connectionName"
      :can-manage-grants="canManageGrants(shareConnection)"
    />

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
import { ref, onMounted, reactive } from "vue";
import { useI18n } from "vue-i18n";
import { ElDialog, ElButton, ElMessage } from "element-plus";
import {
  fetchDatabaseConnectionsInterfaces,
  createDatabaseConnectionApi,
  updateDatabaseConnectionApi,
  deleteDatabaseConnectionApi,
  testDatabaseConnectionApi,
} from "./api";
import {
  SNOWFLAKE,
  accountLabel,
  methodLabel,
  snowflakeDatabaseLabel,
  testSuccessText,
} from "./snowflakeConnection";
import { FullDatabaseConnectionInterface, FullDatabaseConnection } from "./databaseConnectionTypes";
import DatabaseConnectionForm from "./DatabaseConnectionSettings.vue";
import { useDbDialects } from "../../composables/useDbDialects";
import ShareDialog from "../../components/sharing/ShareDialog.vue";
import SharedBadge from "../../components/sharing/SharedBadge.vue";
import { useResourceSharing } from "../../composables/useResourceSharing";
import { translateServerMessage } from "../../i18n/serverMessages";

// State
const { t } = useI18n();
const connectionInterfaces = ref<FullDatabaseConnectionInterface[]>([]);
const isLoading = ref(true);
const dialogVisible = ref(false);
const deleteDialogVisible = ref(false);
const isEditing = ref(false);
const isSubmitting = ref(false);
const isDeleting = ref(false);
const connectionToDelete = ref("");
const activeConnection = ref<FullDatabaseConnection | undefined>(undefined);

const { isMultiUser, isOwned, canManage, canManageGrants } = useResourceSharing();
const { defaultPort } = useDbDialects();
const showShareDialog = ref(false);
const shareConnection = ref<FullDatabaseConnectionInterface | null>(null);

const testing = reactive<Record<string, boolean>>({});

const testConnection = async (connection: FullDatabaseConnectionInterface) => {
  const name = connection.connectionName;
  testing[name] = true;
  try {
    const result = await testDatabaseConnectionApi(name);
    if (result.success) {
      ElMessage.success(testSuccessText(result));
    } else {
      ElMessage.error(result.message || "Connection test failed");
    }
  } finally {
    delete testing[name];
  }
};

const openShare = (c: FullDatabaseConnectionInterface) => {
  shareConnection.value = c;
  showShareDialog.value = true;
};

const fetchConnections = async () => {
  isLoading.value = true;
  try {
    connectionInterfaces.value = await fetchDatabaseConnectionsInterfaces();
  } catch (error) {
    console.error("Error fetching connections:", error);
    ElMessage.error(t("database.loadFailed"));
  } finally {
    isLoading.value = false;
  }
};

const showAddModal = () => {
  isEditing.value = false;
  activeConnection.value = undefined;
  dialogVisible.value = true;
};

const showEditModal = (connection: FullDatabaseConnectionInterface) => {
  isEditing.value = true;
  activeConnection.value = {
    connectionName: connection.connectionName,
    databaseType: connection.databaseType,
    username: connection.username,
    password: "", // Password is not returned from the API
    host: connection.host || "",
    port:
      connection.databaseType === SNOWFLAKE
        ? undefined
        : connection.port || defaultPort(connection.databaseType),
    database: connection.database || "",
    sslEnabled: connection.sslEnabled,
    url: connection.url || "",
    authMethod: connection.authMethod ?? null,
    role: connection.role ?? null,
    warehouse: connection.warehouse ?? null,
  };
  dialogVisible.value = true;
};

const showDeleteModal = (connectionName: string) => {
  connectionToDelete.value = connectionName;
  deleteDialogVisible.value = true;
};

const handleFormSubmit = async (connection: FullDatabaseConnection) => {
  isSubmitting.value = true;
  try {
    if (isEditing.value) {
      await updateDatabaseConnectionApi(connection);
    } else {
      await createDatabaseConnectionApi(connection);
    }
    await fetchConnections();
    dialogVisible.value = false;
    ElMessage.success(t(isEditing.value ? "toasts.connUpdated" : "toasts.connCreated"));
  } catch (error: any) {
    ElMessage.error(
      t(isEditing.value ? "toasts.connUpdateFailed" : "toasts.connCreateFailed", {
        detail: translateServerMessage(error.message) || t("common.unknownError"),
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
    await deleteDatabaseConnectionApi(connectionToDelete.value);
    await fetchConnections();
    deleteDialogVisible.value = false;
    ElMessage.success(t("toasts.connDeleted"));
  } catch (error) {
    ElMessage.error(t("toasts.connDeleteFailed"));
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

onMounted(() => {
  fetchConnections();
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

.method-label {
  font-size: var(--font-size-xs);
  color: var(--color-text-tertiary);
  margin-left: var(--spacing-2);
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
</style>
