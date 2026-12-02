<template>
  <div class="apis-panel">
    <div class="apis-subnav">
      <el-radio-group v-model="view" size="small">
        <el-radio-button value="endpoints">{{ t("apis.endpoints") }}</el-radio-button>
        <el-radio-button value="consumers">{{ t("apis.consumers") }}</el-radio-button>
        <el-radio-button value="delta-sharing" data-testid="apis-delta-sharing">
          Delta Sharing
        </el-radio-button>
      </el-radio-group>
    </div>

    <!-- Published endpoints -->
    <div v-if="view === 'endpoints'">
      <div class="panel-header">
        <h2>{{ t("apis.title") }}</h2>
        <div class="header-actions">
          <el-button size="small" type="primary" @click="openCreate">
            <i class="fa-solid fa-plus" /> {{ t("apis.create") }}
          </el-button>
          <el-button size="small" :loading="loading" @click="load">
            <i class="fa-solid fa-arrows-rotate" /> {{ t("common.refresh") }}
          </el-button>
        </div>
      </div>
      <p class="panel-hint">{{ t("apis.hint") }}</p>

      <EmptyState
        v-if="!loading && endpoints.length === 0"
        icon="fa-solid fa-plug"
        :title="t('apis.emptyTitle')"
        :description="t('apis.emptyBody')"
      />

      <el-table
        v-else
        :data="endpoints"
        size="small"
        @row-click="(row: ApiEndpoint) => emit('view-flow', row.registration_id)"
      >
        <el-table-column :label="t('runDetail.flow')" min-width="160">
          <template #default="{ row }">{{ row.flow_name ?? `#${row.registration_id}` }}</template>
        </el-table-column>
        <el-table-column :label="t('apis.urlColumn')" min-width="240">
          <template #default="{ row }">
            <!-- Stop propagation so selecting/copying the URL doesn't trigger the row's navigation. -->
            <div class="api-url-cell" @click.stop>
              <code class="api-url">{{ baseUrl }}{{ row.path }}</code>
              <el-button
                size="small"
                text
                :title="t('apis.copyUrl')"
                @click.stop="copyUrl(baseUrl + row.path)"
              >
                <i class="fa-solid fa-copy" />
              </el-button>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('runDetail.status')" width="110">
          <template #default="{ row }">
            <span :class="['status-pill', row.enabled ? 'on' : 'off']">
              {{ row.enabled ? t("scheduleDetail.enabled") : t("scheduleDetail.disabled") }}
            </span>
          </template>
        </el-table-column>
        <el-table-column :label="t('apis.params')" width="90">
          <template #default="{ row }">{{ row.parameters.length }}</template>
        </el-table-column>
        <el-table-column width="100">
          <template #default="{ row }">
            <el-button
              size="small"
              text
              type="primary"
              @click.stop="emit('view-flow', row.registration_id)"
            >
              {{ t("apis.manage") }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Create API dialog -->
      <el-dialog v-model="createOpen" :title="t('apis.create')" width="520px" align-center>
        <div v-loading="createLoading">
          <EmptyState
            v-if="!createLoading && publishable.length === 0"
            icon="fa-solid fa-plug"
            :title="t('apis.noPublishableTitle')"
            :description="t('apis.noPublishableBody')"
          />
          <el-form v-else label-position="top">
            <el-form-item :label="t('runDetail.flow')">
              <el-select
                v-model="selectedRegId"
                filterable
                :placeholder="t('apis.selectFlow')"
                class="full"
                @change="onFlowSelected"
              >
                <el-option
                  v-for="f in publishable"
                  :key="f.registration_id"
                  :label="f.file_exists ? f.name : `${f.name} (file missing)`"
                  :value="f.registration_id"
                  :disabled="!f.file_exists"
                />
              </el-select>
            </el-form-item>
            <el-form-item :label="t('apis.urlSlug')">
              <el-input v-model="slug" :placeholder="t('apis.slugPlaceholder')">
                <template #prepend>/api/data/</template>
              </el-input>
            </el-form-item>
          </el-form>
        </div>
        <template #footer>
          <el-button @click="createOpen = false">{{ t("common.cancel") }}</el-button>
          <el-button
            type="primary"
            :loading="publishing"
            :disabled="!selectedRegId || !slug.trim() || publishable.length === 0"
            @click="publish"
          >
            {{ t("apis.publish") }}
          </el-button>
        </template>
      </el-dialog>
    </div>

    <ApiConsumersPanel v-else-if="view === 'consumers'" />
    <DeltaSharingPanel v-else />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute } from "vue-router";
import { ElMessage } from "element-plus";
import { flowfileCorebaseURL } from "../../../config/constants";
import { FlowApiApi, type ApiEndpoint, type PublishableFlow } from "../../api/flowApi.api";
import { EmptyState } from "../../components/common";
import ApiConsumersPanel from "./ApiConsumersPanel.vue";
import DeltaSharingPanel from "./DeltaSharingPanel.vue";
import { API_VIEWS, type ApiView } from "./catalogTabs";

const { t } = useI18n();

const emit = defineEmits<{ (e: "view-flow", registrationId: number): void }>();

const route = useRoute();
// Deep link: ?apiView=consumers or ?apiView=delta-sharing opens that sub-view.
const view = ref<ApiView>(
  (API_VIEWS as readonly string[]).includes(String(route.query.apiView))
    ? (route.query.apiView as ApiView)
    : "endpoints",
);

const endpoints = ref<ApiEndpoint[]>([]);
const loading = ref(false);
const baseUrl = flowfileCorebaseURL.replace(/\/$/, "");

async function load() {
  loading.value = true;
  try {
    endpoints.value = await FlowApiApi.listAllEndpoints();
  } catch {
    ElMessage.error(t("apis.loadFailed"));
  } finally {
    loading.value = false;
  }
}

async function copyUrl(url: string) {
  try {
    await navigator.clipboard.writeText(url);
    ElMessage.success(t("apis.urlCopied"));
  } catch {
    ElMessage.error(t("common.copyFailed"));
  }
}

// --- Create API dialog ---
const createOpen = ref(false);
const createLoading = ref(false);
const publishing = ref(false);
const publishable = ref<PublishableFlow[]>([]);
const selectedRegId = ref<number | null>(null);
const slug = ref("");

/** Turn a flow name into a url-safe slug (the backend re-validates/normalizes). */
function slugify(name: string): string {
  return name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

async function openCreate() {
  createOpen.value = true;
  createLoading.value = true;
  selectedRegId.value = null;
  slug.value = "";
  try {
    publishable.value = await FlowApiApi.listPublishableFlows();
  } catch {
    ElMessage.error(t("catalogToasts.loadPublishableFlowsFailed"));
  } finally {
    createLoading.value = false;
  }
}

function onFlowSelected(regId: number) {
  const flow = publishable.value.find((f) => f.registration_id === regId);
  if (flow) slug.value = slugify(flow.name);
}

async function publish() {
  if (!selectedRegId.value || !slug.value.trim()) return;
  publishing.value = true;
  try {
    const ep = await FlowApiApi.publishEndpoint({
      registration_id: selectedRegId.value,
      slug: slug.value.trim(),
    });
    createOpen.value = false;
    ElMessage.success(t("catalogToasts.apiPublished"));
    // A fresh endpoint has no key yet (calls return 401), so drop the user into the
    // flow's API panel to mint a key and test it.
    emit("view-flow", ep.registration_id);
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
    ElMessage.error(detail ?? "Failed to publish");
  } finally {
    publishing.value = false;
  }
}

onMounted(load);
</script>

<style scoped>
.apis-panel {
  padding: 16px;
}
.apis-subnav {
  margin-bottom: 12px;
}
.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.panel-header h2 {
  font-size: 18px;
  margin: 0;
}
.header-actions {
  display: flex;
  gap: 8px;
}
.full {
  width: 100%;
}
.panel-hint {
  font-size: 13px;
  color: var(--color-text-secondary);
  margin: 4px 0 16px;
}
.api-url-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}
.api-url {
  font-family: var(--font-mono, monospace);
  font-size: 12px;
  word-break: break-all;
  cursor: text;
  user-select: text;
}
.status-pill {
  font-size: 12px;
  padding: 1px 8px;
  border-radius: 10px;
}
.status-pill.on {
  background-color: var(--color-success-light);
  color: var(--color-success, #1e7e34);
}
.status-pill.off {
  background-color: var(--color-background-secondary);
  color: var(--color-text-secondary);
}
</style>
