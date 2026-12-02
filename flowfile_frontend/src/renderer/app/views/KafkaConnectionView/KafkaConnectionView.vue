<template>
  <div class="kafka-connection-manager-container">
    <div class="mb-3">
      <h2 class="page-title">{{ t("kafka.title") }}</h2>
      <p class="description-text">
        {{ t("kafka.description") }}
      </p>
    </div>

    <div class="card mb-3">
      <div class="card-header">
        <h3 class="card-title">{{ t("cloud.yourConnections", { count: connections.length }) }}</h3>
        <button class="btn btn-primary" @click="showAddModal">
          <i class="fa-solid fa-plus"></i> {{ t("database.addConnection") }}
        </button>
      </div>
      <div class="card-content">
        <!-- Info box -->
        <div class="info-box mb-3">
          <i class="fa-solid fa-info-circle"></i>
          <div>
            <p>
              <strong>{{ t("kafka.whatAre") }}</strong>
            </p>
            <p>
              {{ t("kafka.whatAreBody") }}
            </p>
          </div>
        </div>

        <!-- Loading state -->
        <div v-if="isLoading" class="loading-state">
          <div class="loading-spinner"></div>
          <p>{{ t("database.loading") }}</p>
        </div>

        <!-- Empty state -->
        <div v-else-if="connections.length === 0" class="empty-state">
          <i class="fa-solid fa-tower-broadcast"></i>
          <p>{{ t("kafka.empty") }}</p>
          <p class="hint-text">
            {{ t("kafka.emptyHint") }}
          </p>
        </div>

        <!-- List of connections -->
        <div v-else class="connections-list">
          <div
            v-for="connection in connections"
            :key="`${connection.source === 'hub' ? 'hub' : 'own'}-${connection.id}`"
            class="connection-item"
          >
            <div class="connection-info">
              <div class="connection-name">
                <i class="fa-solid fa-tower-broadcast"></i>
                <span>{{ connection.connection_name }}</span>
                <span class="badge">{{ connection.security_protocol }}</span>
                <span v-if="connection.sasl_mechanism" class="badge auth-badge">
                  {{ connection.sasl_mechanism }}
                </span>
                <span v-if="connection.source === 'hub'" class="badge">From your hub</span>
              </div>
              <div class="connection-details">
                <span>{{ connection.bootstrap_servers }}</span>
                <span v-if="connection.sasl_username">
                  <span class="separator">&#8226;</span>
                  {{ t("kafka.user") }} {{ connection.sasl_username }}
                </span>
                <span v-if="connection.schema_registry_url">
                  <span class="separator">&#8226;</span>
                  {{ t("kafka.schemaRegistry") }}
                </span>
              </div>
            </div>
            <div v-if="connection.source !== 'hub'" class="connection-actions">
              <button
                type="button"
                class="btn btn-secondary"
                :loading="testingConnectionId === connection.id"
                @click="handleTestConnection(connection.id)"
              >
                <i class="fa-solid fa-plug"></i>
                <span>{{ t("kafka.test") }}</span>
              </button>
              <button type="button" class="btn btn-secondary" @click="showEditModal(connection)">
                <i class="fa-solid fa-edit"></i>
                <span>{{ t("database.modify") }}</span>
              </button>
              <button type="button" class="btn btn-danger" @click="showDeleteModal(connection)">
                <i class="fa-solid fa-trash-alt"></i>
                <span>{{ t("common.delete") }}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="card mb-3">
      <div class="card-header">
        <h3 class="card-title">{{ t("kafka.syncs") }}</h3>
        <button
          class="btn btn-primary"
          :disabled="connections.length === 0"
          @click="showCreateSync = true"
        >
          <i class="fa-solid fa-rotate"></i> {{ t("kafka.createSync") }}
        </button>
      </div>
      <div class="card-content">
        <div class="info-box">
          <i class="fa-solid fa-info-circle"></i>
          <div>
            <p>
              <strong>{{ t("kafka.whatIsSync") }}</strong>
            </p>
            <p>
              {{ t("kafka.whatIsSyncBody") }}
            </p>
            <p v-if="connections.length === 0" class="hint-text">
              {{ t("kafka.addConnectionFirst") }}
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- Add/Edit Modal -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEditing ? t('kafka.editTitle') : t('kafka.addTitle')"
      width="600px"
      :before-close="handleCloseDialog"
    >
      <div class="modal-description mb-3">
        <p>
          {{ t("kafka.formDescription") }}
        </p>
      </div>
      <KafkaConnectionSettings
        :initial-connection="activeConnection"
        :is-submitting="isSubmitting"
        :is-editing="isEditing"
        @submit="handleFormSubmit"
        @cancel="dialogVisible = false"
      />
    </el-dialog>

    <!-- Delete Confirmation Modal -->
    <el-dialog
      v-model="deleteDialogVisible"
      :title="t('database.deleteTitle')"
      width="400px"
      :before-close="handleCloseDeleteDialog"
    >
      <p>
        {{ t("database.deleteConfirmPrefix") }}
        <strong>{{ connectionToDelete?.connection_name }}</strong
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

    <CreateSyncModal
      :visible="showCreateSync"
      @close="showCreateSync = false"
      @created="handleSyncCreated"
    />
  </div>
</template>

<script lang="ts" setup>
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useI18n } from "vue-i18n";
import { ElDialog, ElButton, ElMessage, ElMessageBox } from "element-plus";
import {
  fetchKafkaConnections,
  createKafkaConnection,
  updateKafkaConnection,
  deleteKafkaConnection,
  testKafkaConnection,
} from "./api";
import type { KafkaConnectionOut, KafkaConnectionCreate } from "./KafkaConnectionTypes";
import KafkaConnectionSettings from "./KafkaConnectionSettings.vue";
import CreateSyncModal from "./CreateSyncModal.vue";
import { translateServerMessage } from "@/i18n/serverMessages";

const router = useRouter();
const { t } = useI18n();

// State
const connections = ref<KafkaConnectionOut[]>([]);
const isLoading = ref(true);
const dialogVisible = ref(false);
const deleteDialogVisible = ref(false);
const isEditing = ref(false);
const isSubmitting = ref(false);
const isDeleting = ref(false);
const testingConnectionId = ref<number | null>(null);
const connectionToDelete = ref<KafkaConnectionOut | null>(null);
const activeConnection = ref<KafkaConnectionCreate | undefined>(undefined);
const editingConnectionId = ref<number | null>(null);
const showCreateSync = ref(false);

const handleSyncCreated = async (flowId: number) => {
  showCreateSync.value = false;
  try {
    await ElMessageBox.confirm(
      t("kafkaToasts.syncCreatedBody"),
      t("kafkaToasts.syncCreatedTitle"),
      {
        confirmButtonText: t("kafkaToasts.setUpSchedule"),
        cancelButtonText: t("kernelSetup.later"),
        type: "success",
      },
    );
    router.push({ name: "catalog", query: { tab: "schedules", scheduleFlowId: String(flowId) } });
  } catch {
    // "Later" — stay on the Kafka page; the sync is already created.
  }
};

const fetchConnections = async () => {
  isLoading.value = true;
  try {
    connections.value = await fetchKafkaConnections();
  } catch (error) {
    console.error("Error fetching connections:", error);
    ElMessage.error(t("kafkaToasts.loadFailed"));
  } finally {
    isLoading.value = false;
  }
};

const showAddModal = () => {
  isEditing.value = false;
  editingConnectionId.value = null;
  activeConnection.value = undefined;
  dialogVisible.value = true;
};

const showEditModal = (connection: KafkaConnectionOut) => {
  isEditing.value = true;
  editingConnectionId.value = connection.id;
  activeConnection.value = {
    connection_name: connection.connection_name,
    bootstrap_servers: connection.bootstrap_servers,
    security_protocol: connection.security_protocol as KafkaConnectionCreate["security_protocol"],
    sasl_mechanism: connection.sasl_mechanism,
    sasl_username: connection.sasl_username,
    sasl_password: null,
    ssl_ca_location: null,
    ssl_cert_location: null,
    ssl_key_pem: null,
    schema_registry_url: connection.schema_registry_url,
    extra_config: null,
  };
  dialogVisible.value = true;
};

const showDeleteModal = (connection: KafkaConnectionOut) => {
  connectionToDelete.value = connection;
  deleteDialogVisible.value = true;
};

const handleFormSubmit = async (connection: KafkaConnectionCreate) => {
  isSubmitting.value = true;
  try {
    if (isEditing.value && editingConnectionId.value !== null) {
      await updateKafkaConnection(editingConnectionId.value, connection);
    } else {
      await createKafkaConnection(connection);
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

const handleTestConnection = async (connectionId: number) => {
  testingConnectionId.value = connectionId;
  try {
    const result = await testKafkaConnection(connectionId);
    if (result.success) {
      ElMessage.success(t("kafkaToasts.testOk", { n: result.topics_found }));
    } else {
      ElMessage.error(t("kafkaToasts.testFailedDetail", { detail: result.message }));
    }
  } catch (error) {
    ElMessage.error(t("kafkaToasts.testFailed"));
  } finally {
    testingConnectionId.value = null;
  }
};

const handleDeleteConnection = async () => {
  if (!connectionToDelete.value) return;

  isDeleting.value = true;
  try {
    await deleteKafkaConnection(connectionToDelete.value.id);
    await fetchConnections();
    deleteDialogVisible.value = false;
    ElMessage.success(t("toasts.connDeleted"));
  } catch (error) {
    ElMessage.error(t("toasts.connDeleteFailed"));
  } finally {
    isDeleting.value = false;
    connectionToDelete.value = null;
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

.fa-tower-broadcast {
  color: var(--color-accent);
}
</style>
