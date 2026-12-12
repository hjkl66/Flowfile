<template>
  <div class="delta-sharing-panel" data-testid="delta-sharing-panel">
    <div class="header">
      <div>
        <h2>Delta Sharing</h2>
        <p class="panel-hint">{{ t("deltaSharing.panelHint") }}</p>
      </div>
      <el-button size="small" :loading="loading" @click="load">
        <i class="fa-solid fa-arrows-rotate" /> {{ t("deltaSharing.refresh") }}
      </el-button>
    </div>

    <el-alert
      v-if="status && !status.enabled"
      type="warning"
      :closable="false"
      show-icon
      :title="t('deltaSharing.disabledAlert')"
      class="block"
    />

    <el-card v-else class="create-card" shadow="never">
      <template #header
        ><span>{{ t("deltaSharing.newShare") }}</span></template
      >
      <div class="create-row">
        <el-input
          v-model="newShare.name"
          :placeholder="t('deltaSharing.namePlaceholder')"
          class="grow"
          data-testid="delta-share-name"
          @keyup.enter="createShare"
        />
        <el-input
          v-model="newShare.description"
          :placeholder="t('deltaSharing.descriptionPlaceholder')"
          class="grow"
        />
        <el-button
          type="primary"
          :loading="creating"
          :disabled="!!newShareError"
          data-testid="delta-share-create"
          @click="createShare"
        >
          <i class="fa-solid fa-plus btn-icon" /> {{ t("deltaSharing.create") }}
        </el-button>
      </div>
      <p v-if="newShare.name && newShareError" class="field-error">{{ newShareError }}</p>
    </el-card>

    <el-table v-loading="loading" :data="shares" class="shares-table" data-testid="delta-shares">
      <el-table-column :label="t('deltaSharing.colShare')" min-width="160">
        <template #default="{ row }">
          <strong>{{ row.name }}</strong>
          <div v-if="row.description" class="muted">{{ row.description }}</div>
        </template>
      </el-table-column>
      <el-table-column :label="t('deltaSharing.colTables')" width="90" align="center">
        <template #default="{ row }">{{ row.tables.length }}</template>
      </el-table-column>
      <el-table-column :label="t('deltaSharing.colRecipients')" width="110" align="center">
        <template #default="{ row }">{{ row.recipients.length }}</template>
      </el-table-column>
      <el-table-column :label="t('deltaSharing.colActions')" width="180" align="right">
        <template #default="{ row }">
          <el-button size="small" @click="openManage(row)">{{
            t("deltaSharing.manage")
          }}</el-button>
          <el-button size="small" type="danger" plain @click="deleteShare(row)">{{
            t("deltaSharing.delete")
          }}</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <span class="muted">{{ t("deltaSharing.emptyShares") }}</span>
      </template>
    </el-table>

    <el-drawer
      v-model="drawerOpen"
      :title="
        active ? t('deltaSharing.drawerTitle', { name: active.name }) : t('deltaSharing.colShare')
      "
      size="600px"
      destroy-on-close
    >
      <div v-if="active" class="drawer-body" data-testid="delta-share-drawer">
        <section class="drawer-section">
          <h3>{{ t("deltaSharing.tablesHeading") }}</h3>
          <p class="muted">
            {{ t("deltaSharing.tablesHint", { qualified: qualifiedPattern }) }}
          </p>
          <div class="row">
            <el-select
              v-model="tablesToAdd"
              multiple
              collapse-tags
              collapse-tags-tooltip
              filterable
              :placeholder="t('deltaSharing.addTablesPlaceholder')"
              class="grow"
              :loading="eligibleLoading"
              data-testid="delta-share-table-select"
              @visible-change="(open: boolean) => open && loadEligible()"
            >
              <el-option
                v-for="tbl in offeredTables"
                :key="tbl.table_id"
                :label="tbl.catalog_name"
                :value="tbl.table_id"
                :disabled="!!tbl.refusal"
              >
                <span :title="tbl.refusal ?? ''">{{ tbl.catalog_name }}</span>
                <span v-if="tbl.refusal" class="option-note">{{
                  t("deltaSharing.cannotBeShared")
                }}</span>
              </el-option>
            </el-select>
            <el-button
              type="primary"
              :disabled="tablesToAdd.length === 0"
              :loading="busy"
              data-testid="delta-share-table-add"
              @click="addTable"
            >
              {{ t("deltaSharing.add") }}
            </el-button>
          </div>
          <el-table :data="active.tables" size="small" class="section-table">
            <el-table-column :label="t('deltaSharing.colCatalogTable')" min-width="150">
              <template #default="{ row }">
                <span>{{ row.catalog_name }}</span>
                <div v-if="!row.served" class="refusal">{{ row.refusal }}</div>
              </template>
            </el-table-column>
            <el-table-column :label="t('deltaSharing.colSharedAs')" min-width="150">
              <template #default="{ row }">
                <code class="code-chip">{{ row.schema_name }}.{{ row.table_name }}</code>
              </template>
            </el-table-column>
            <el-table-column :label="t('deltaSharing.colHistory')" width="80" align="center">
              <template #default="{ row }">
                <el-switch
                  :model-value="row.share_history"
                  size="small"
                  :title="t('deltaSharing.historyTooltip')"
                  @change="(v: string | number | boolean) => setHistory(row, Boolean(v))"
                />
              </template>
            </el-table-column>
            <el-table-column width="60" align="right">
              <template #default="{ row }">
                <el-button
                  size="small"
                  text
                  type="danger"
                  :title="t('deltaSharing.remove')"
                  @click="removeTable(row)"
                >
                  <i class="fa-solid fa-xmark" />
                </el-button>
              </template>
            </el-table-column>
            <template #empty
              ><span class="muted">{{ t("deltaSharing.emptyTables") }}</span></template
            >
          </el-table>
        </section>

        <section class="drawer-section">
          <h3>{{ t("deltaSharing.recipientsHeading") }}</h3>
          <p class="muted">{{ t("deltaSharing.recipientsHint") }}</p>
          <div class="row">
            <el-select
              v-model="consumerToGrant"
              filterable
              :placeholder="t('deltaSharing.grantPlaceholder')"
              class="grow"
              data-testid="delta-share-consumer-select"
            >
              <el-option
                v-for="c in grantableConsumers"
                :key="c.id"
                :label="c.enabled ? c.name : `${c.name} (disabled)`"
                :value="c.id"
              />
            </el-select>
            <el-button
              :disabled="consumerToGrant === null"
              :loading="busy"
              data-testid="delta-share-grant"
              @click="grant"
            >
              {{ t("deltaSharing.grant") }}
            </el-button>
          </div>
          <el-table :data="active.recipients" size="small" class="section-table">
            <el-table-column :label="t('deltaSharing.colConsumer')" min-width="160">
              <template #default="{ row }">
                {{ row.name }}
                <span v-if="!row.enabled" class="muted">(disabled)</span>
              </template>
            </el-table-column>
            <el-table-column width="250" align="right">
              <template #default="{ row }">
                <el-button
                  size="small"
                  :data-testid="`delta-share-profile-${row.consumer_id}`"
                  @click="openProfile(row)"
                >
                  <i class="fa-solid fa-file-arrow-down btn-icon" />
                  {{ t("deltaSharing.profileFile") }}
                </el-button>
                <el-button size="small" text type="danger" @click="revoke(row)">{{
                  t("deltaSharing.revoke")
                }}</el-button>
              </template>
            </el-table-column>
            <template #empty
              ><span class="muted">{{ t("deltaSharing.emptyRecipients") }}</span></template
            >
          </el-table>
        </section>
      </div>
    </el-drawer>

    <el-dialog
      v-model="profileOpen"
      :title="
        profileFor
          ? t('deltaSharing.profileTitle', { name: profileFor.name })
          : t('deltaSharing.profileTitlePlain')
      "
      width="620px"
      align-center
      @closed="profile = null"
    >
      <div v-if="!profile" class="profile-form">
        <p class="muted">{{ t("deltaSharing.profileIntro") }}</p>
        <el-form label-position="top">
          <el-form-item :label="t('deltaSharing.endpointLabel')">
            <el-input
              v-model="profileEndpoint"
              :disabled="!!status?.endpoint"
              data-testid="delta-share-endpoint"
            >
              <template #append>/delta-sharing</template>
            </el-input>
            <p v-if="status?.endpoint" class="muted">
              {{ t("deltaSharing.endpointSetByServer", { endpoint: status.endpoint }) }}
            </p>
            <p v-else-if="endpointIsLoopback" class="field-warning">
              {{ t("deltaSharing.endpointLoopbackWarning") }}
            </p>
          </el-form-item>
          <el-form-item :label="t('deltaSharing.expiryLabel')">
            <el-input-number v-model="profileDays" :min="1" :max="3650" controls-position="right" />
          </el-form-item>
        </el-form>
      </div>
      <div v-else class="profile-result" data-testid="delta-share-profile-result">
        <ol class="steps">
          <li>
            <strong>{{
              t("deltaSharing.stepSaveFile", {
                file: profile.file_name,
                prefix: profile.key_prefix,
              })
            }}</strong>
          </li>
          <li>{{ t("deltaSharing.stepInstall") }} <code>pip install delta-sharing</code></li>
          <li>{{ t("deltaSharing.stepPoint") }}</li>
        </ol>
        <div class="row reader-head">
          <el-radio-group v-model="readerKind" size="small" data-testid="delta-share-reader-kind">
            <el-radio-button v-for="k in READER_KINDS" :key="k.key" :value="k.key">
              {{ k.label }}
            </el-radio-button>
          </el-radio-group>
          <el-select
            v-if="profile.table_urls.length > 1"
            v-model="readerTable"
            size="small"
            class="reader-table"
            data-testid="delta-share-reader-table"
          >
            <el-option v-for="t in profile.table_urls" :key="t" :label="t" :value="t" />
          </el-select>
        </div>
        <pre class="code-block" data-testid="delta-share-reader-code">{{ snippet }}</pre>
        <p v-if="readerKind === 'inline'" class="muted">
          {{ t("deltaSharing.inlineTokenHint", { var: TOKEN_ENV_VAR }) }}
        </p>
        <p class="muted">
          {{ t("deltaSharing.tablesReadable", { count: profile.table_urls.length }) }}
          <code v-for="t in profile.table_urls" :key="t" class="table-url">{{ t }}</code>
        </p>
        <details class="file-details">
          <summary>{{ t("deltaSharing.showProfile") }}</summary>
          <pre class="code-block">{{ profileText }}</pre>
        </details>
      </div>
      <template #footer>
        <template v-if="!profile">
          <el-button @click="profileOpen = false">{{ t("deltaSharing.cancel") }}</el-button>
          <el-button
            type="primary"
            :loading="busy"
            data-testid="delta-share-profile-create"
            @click="createProfile"
          >
            {{ t("deltaSharing.createProfile") }}
          </el-button>
        </template>
        <template v-else>
          <el-button @click="copy(snippet)">{{ t("deltaSharing.copyCode") }}</el-button>
          <el-button @click="copy(profileText)">{{ t("deltaSharing.copyFile") }}</el-button>
          <el-button type="primary" data-testid="delta-share-profile-save" @click="saveProfile">
            <i class="fa-solid fa-download btn-icon" /> Save {{ profile.file_name }}
          </el-button>
        </template>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { flowfileCorebaseURL } from "../../../config/constants";
import i18n from "../../i18n";
import { ApiConsumersApi, type ApiConsumer } from "../../api/apiConsumers.api";
import {
  DeltaSharingApi,
  type DeltaShare,
  type DeltaShareEligibleTable,
  type DeltaShareProfile,
  type DeltaShareRecipient,
  type DeltaShareTable,
  type DeltaSharingStatus,
} from "../../api/deltaSharing.api";
import { detailOf } from "../../utils/apiDetail";
import { copyTextEverywhere } from "../../utils/clipboardUtils";
import { saveFile } from "../../utils/tableExport";
import {
  addFailuresMessage,
  apiBase,
  isLoopbackEndpoint,
  READER_KINDS,
  readerSnippets,
  TOKEN_ENV_VAR,
  type ReaderKind,
  profileFileText,
  shareNameError,
  tablesToOffer,
} from "./deltaSharing";

// The panel is mounted without the i18n plugin in its unit test, so translate
// through the shared instance rather than the component-scoped composer.
const t = (key: string, named?: Record<string, unknown>): string =>
  named ? i18n.global.t(key, named) : i18n.global.t(key);

const qualifiedPattern = computed(() => `${active.value?.name ?? ""}.<schema>.<table>`);

const status = ref<DeltaSharingStatus | null>(null);
const shares = ref<DeltaShare[]>([]);
const consumers = ref<ApiConsumer[]>([]);
const loading = ref(false);
const creating = ref(false);
const busy = ref(false);
const newShare = reactive({ name: "", description: "" });
const newShareError = computed(() => shareNameError(newShare.name));

const drawerOpen = ref(false);
const active = ref<DeltaShare | null>(null);
const eligible = ref<DeltaShareEligibleTable[]>([]);
const eligibleLoading = ref(false);
const tablesToAdd = ref<number[]>([]);
const consumerToGrant = ref<number | null>(null);

const profileOpen = ref(false);
const profileFor = ref<DeltaShareRecipient | null>(null);
const profileEndpoint = ref(apiBase(flowfileCorebaseURL));
const profileDays = ref<number | undefined>(undefined);
const profile = ref<DeltaShareProfile | null>(null);

const offeredTables = computed(() =>
  tablesToOffer(eligible.value, active.value?.tables.map((t) => t.table_id) ?? []),
);
const grantableConsumers = computed(() => {
  const granted = new Set(active.value?.recipients.map((r) => r.consumer_id) ?? []);
  return consumers.value.filter((c) => !granted.has(c.id));
});
const endpointIsLoopback = computed(() => isLoopbackEndpoint(profileEndpoint.value));
const profileText = computed(() => (profile.value ? profileFileText(profile.value) : ""));
const readerKind = ref<ReaderKind>("pandas");
const readerTable = ref<string | null>(null);
const snippet = computed(() =>
  profile.value ? readerSnippets(profile.value, readerTable.value)[readerKind.value] : "",
);

async function load() {
  loading.value = true;
  try {
    status.value = await DeltaSharingApi.status();
    if (!status.value.enabled) {
      shares.value = [];
      return;
    }
    const [list, consumerList] = await Promise.all([
      DeltaSharingApi.listShares(),
      ApiConsumersApi.listConsumers(),
    ]);
    shares.value = list;
    consumers.value = consumerList;
    if (active.value) {
      active.value = list.find((s) => s.id === active.value?.id) ?? null;
    }
  } catch (e) {
    ElMessage.error(detailOf(e, "Failed to load shares"));
  } finally {
    loading.value = false;
  }
}

function replaceShare(updated: DeltaShare) {
  // An answer for a share the drawer no longer shows only updates the list.
  if (active.value?.id === updated.id) active.value = updated;
  shares.value = shares.value.map((s) => (s.id === updated.id ? updated : s));
}

async function createShare() {
  if (newShareError.value) return;
  creating.value = true;
  try {
    const share = await DeltaSharingApi.createShare(
      newShare.name.trim(),
      newShare.description.trim() || null,
    );
    shares.value = [...shares.value, share].sort((a, b) => a.name.localeCompare(b.name));
    newShare.name = "";
    newShare.description = "";
    openManage(share);
  } catch (e) {
    ElMessage.error(detailOf(e, "Failed to create the share"));
  } finally {
    creating.value = false;
  }
}

async function deleteShare(share: DeltaShare) {
  try {
    await ElMessageBox.confirm(
      i18n.global.t("deltaSharing.deleteConfirm", { name: share.name }),
      i18n.global.t("deltaSharing.deleteTitle"),
      { type: "warning", confirmButtonText: "Delete" },
    );
  } catch {
    return;
  }
  try {
    await DeltaSharingApi.deleteShare(share.id);
    shares.value = shares.value.filter((s) => s.id !== share.id);
    if (active.value?.id === share.id) drawerOpen.value = false;
  } catch (e) {
    ElMessage.error(detailOf(e, "Failed to delete the share"));
  }
}

// Bumped on every Manage, so a late answer never resets the picks of a drawer opened since.
let drawerOpening = 0;

function openManage(share: DeltaShare) {
  drawerOpening += 1;
  active.value = share;
  tablesToAdd.value = [];
  consumerToGrant.value = null;
  drawerOpen.value = true;
  loadEligible();
}

async function loadEligible() {
  eligibleLoading.value = true;
  try {
    eligible.value = await DeltaSharingApi.eligibleTables();
  } catch (e) {
    ElMessage.error(detailOf(e, "Failed to load catalog tables"));
  } finally {
    eligibleLoading.value = false;
  }
}

async function run(action: () => Promise<DeltaShare>, failure: string) {
  busy.value = true;
  try {
    replaceShare(await action());
    return true;
  } catch (e) {
    ElMessage.error(detailOf(e, failure));
    return false;
  } finally {
    busy.value = false;
  }
}

async function addTable() {
  const share = active.value;
  const ids = [...tablesToAdd.value];
  if (!share || ids.length === 0) return;
  const opening = drawerOpening;
  busy.value = true;
  try {
    const { share: updated, failures } = await DeltaSharingApi.addTables(share.id, ids);
    if (updated) replaceShare(updated);
    if (opening === drawerOpening) tablesToAdd.value = failures.map((f) => f.tableId);
    if (failures.length) {
      ElMessage({
        type: "error",
        duration: 8000,
        message: addFailuresMessage(failures, eligible.value),
        customClass: "message-lines",
      });
    }
  } finally {
    busy.value = false;
  }
}

async function removeTable(row: DeltaShareTable) {
  const share = active.value;
  if (!share) return;
  await run(() => DeltaSharingApi.removeTable(share.id, row.id), "Failed to remove the table");
}

async function setHistory(row: DeltaShareTable, value: boolean) {
  const share = active.value;
  if (!share) return;
  await run(
    () => DeltaSharingApi.updateTable(share.id, row.id, { share_history: value }),
    "Failed to update the table",
  );
}

async function grant() {
  const share = active.value;
  const consumerId = consumerToGrant.value;
  if (!share || consumerId === null) return;
  const opening = drawerOpening;
  const granted = await run(
    () => DeltaSharingApi.grant(share.id, consumerId),
    "Failed to grant the share",
  );
  if (granted && opening === drawerOpening) consumerToGrant.value = null;
}

async function revoke(row: DeltaShareRecipient) {
  const share = active.value;
  if (!share) return;
  await run(() => DeltaSharingApi.revoke(share.id, row.consumer_id), "Failed to revoke");
}

function openProfile(row: DeltaShareRecipient) {
  profileFor.value = row;
  profile.value = null;
  profileDays.value = undefined;
  profileOpen.value = true;
}

async function createProfile() {
  const share = active.value;
  const recipient = profileFor.value;
  if (!share || !recipient) return;
  busy.value = true;
  try {
    profile.value = await DeltaSharingApi.createProfile(share.id, {
      consumer_id: recipient.consumer_id,
      endpoint: status.value?.endpoint ? undefined : profileEndpoint.value,
      expires_in_days: profileDays.value ?? null,
    });
    readerKind.value = "pandas";
    readerTable.value = profile.value.table_urls[0] ?? null;
  } catch (e) {
    ElMessage.error(detailOf(e, "Failed to create the profile"));
  } finally {
    busy.value = false;
  }
}

async function saveProfile() {
  if (!profile.value) return;
  const blob = new Blob([profileText.value], { type: "application/json" });
  await saveFile(blob, profile.value.file_name, {
    name: "Delta Sharing profile",
    extensions: ["share"],
  });
}

async function copy(text: string) {
  if (await copyTextEverywhere(text)) ElMessage.success(i18n.global.t("common.copied"));
  else ElMessage.error(i18n.global.t("deltaSharing.copyFailed"));
}

onMounted(load);
</script>

<style scoped src="./apiSubPanel.css"></style>

<style scoped>
.delta-sharing-panel {
  padding: 0;
}
.block {
  margin-bottom: 16px;
}
.shares-table,
.section-table {
  width: 100%;
}
.section-table {
  margin-top: 8px;
}
.field-error,
.refusal {
  color: var(--color-danger, #c0392b);
  font-size: 12px;
  margin: 4px 0 0;
}
.field-warning {
  color: var(--color-warning, #b7791f);
  font-size: 12px;
  margin: 4px 0 0;
  line-height: 1.4;
}
.option-note {
  float: right;
  color: var(--color-text-secondary);
  font-size: 12px;
  margin-left: 12px;
}
.steps {
  margin: 0 0 8px;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.6;
}
.steps code,
.muted code {
  font-family: var(--font-mono, monospace);
  font-size: 12px;
}
.reader-head {
  justify-content: space-between;
  margin-top: 4px;
}
.reader-table {
  width: 240px;
}
.table-url {
  margin-left: 6px;
}
.file-details summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.code-block {
  background-color: var(--color-background-secondary);
  border: 1px solid var(--color-border-primary);
  border-radius: 6px;
  padding: 10px 12px;
  font-family: var(--font-mono, monospace);
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-all;
  margin: 6px 0 12px;
}
</style>
