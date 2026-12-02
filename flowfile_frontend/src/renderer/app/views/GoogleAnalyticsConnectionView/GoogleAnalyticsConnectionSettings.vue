<template>
  <el-form :model="form" label-position="top" @submit.prevent>
    <el-form-item :label="t('gaConn.connectionName')" required>
      <el-input
        v-model="form.connectionName"
        :placeholder="t('gaConn.connectionNamePlaceholder')"
        :disabled="isEditing"
      />
      <div class="hint-text">{{ t("gaConn.connectionNameHint") }}</div>
    </el-form-item>

    <el-form-item :label="t('gaConn.authMethod')">
      <el-radio-group v-model="form.authMethod">
        <el-radio-button value="service_account">{{ t("gaConn.serviceAccount") }}</el-radio-button>
        <el-radio-button value="oauth">{{ t("gaConn.signInWithGoogle") }}</el-radio-button>
      </el-radio-group>
      <div class="hint-text">
        {{ t("gaConn.authHintBefore") }} <strong>{{ t("gaConn.serviceAccount") }}</strong>
        {{ t("gaConn.authHintMiddle") }} <strong>{{ t("gaConn.signInWithGoogle") }}</strong>
        {{ t("gaConn.authHintAfter") }}
      </div>
    </el-form-item>

    <el-form-item :label="t('common.description')">
      <el-input v-model="form.description" :placeholder="t('gaConn.descriptionPlaceholder')" />
    </el-form-item>

    <el-form-item :label="t('gaConn.defaultPropertyId')">
      <el-input v-model="form.defaultPropertyId" placeholder="e.g. 123456789" />
      <div class="hint-text">{{ t("gaConn.defaultPropertyHint") }}</div>
    </el-form-item>

    <el-form-item
      v-if="form.authMethod === 'service_account'"
      :required="!isEditing || initialConnection?.authMethod !== 'service_account'"
    >
      <template #label>
        <span class="field-label-row">
          <span>{{ t("gaConn.serviceAccountKey") }}</span>
          <el-popover
            placement="bottom-end"
            :width="468"
            trigger="click"
            popper-class="sa-help-popover"
          >
            <template #reference>
              <button type="button" class="field-help-trigger">
                <i class="fa-solid fa-circle-question"></i>
                {{ t("gaConn.howToCreate") }}
              </button>
            </template>
            <div class="sa-help">
              <p class="sa-help-title">{{ t("gaConn.helpTitle") }}</p>
              <p class="sa-help-intro">{{ t("gaConn.helpIntro") }}</p>
              <ol class="sa-help-steps">
                <li>
                  <strong>{{ t("gaConn.step1Title") }}</strong> {{ t("gaConn.step1Open") }}
                  <SetupLink href="https://console.cloud.google.com/iam-admin/serviceaccounts">
                    Service Accounts
                  </SetupLink>
                  {{ t("gaConn.step1After") }}
                </li>
                <li>
                  <strong>{{ t("gaConn.step2Title") }}</strong> {{ t("gaConn.step2Open") }}
                  <SetupLink
                    href="https://console.cloud.google.com/apis/library/analyticsdata.googleapis.com"
                  >
                    Analytics Data API
                  </SetupLink>
                  {{ t("gaConn.step2After") }}
                  <span class="sa-help-note">
                    <i class="fa-solid fa-circle-check"></i>
                    {{ t("gaConn.step2Note") }}
                  </span>
                </li>
                <li>
                  <strong>{{ t("gaConn.step3Title") }}</strong> {{ t("gaConn.step3Body") }}
                </li>
                <li>
                  <strong>{{ t("gaConn.step4Title") }}</strong> {{ t("gaConn.step4In") }}
                  <SetupLink href="https://analytics.google.com/analytics/web/">
                    Google Analytics → Admin → Property access management
                  </SetupLink>
                  {{ t("gaConn.step4After") }}
                </li>
                <li>
                  <strong>{{ t("gaConn.step5Title") }}</strong> {{ t("gaConn.step5Body") }}
                </li>
              </ol>
              <p class="sa-help-tip">
                <i class="fa-solid fa-lightbulb"></i>
                <span>{{ t("gaConn.helpTip") }}</span>
              </p>
              <button type="button" class="sa-help-wizard-link" @click="emit('open-wizard')">
                <i class="fa-solid fa-wand-magic-sparkles"></i>
                {{ t("gaConn.useGuidedSetup") }}
              </button>
            </div>
          </el-popover>
        </span>
      </template>
      <el-input
        v-model="form.serviceAccountKey"
        type="textarea"
        :rows="5"
        :placeholder="
          isEditing && initialConnection?.authMethod === 'service_account'
            ? t('gaConn.keepExistingKey')
            : t('gaConn.pasteKeyHere')
        "
      />
      <div class="hint-text">
        {{ t("gaConn.keyHintBefore") }} <strong>{{ t("gaConn.viewer") }}</strong>
        {{ t("gaConn.keyHintAfter") }}
        <span
          v-if="
            isEditing &&
            initialConnection?.authMethod === 'service_account' &&
            initialConnection?.oauthUserEmail
          "
        >
          {{ t("gaConn.currentServiceAccount", { email: initialConnection.oauthUserEmail }) }}
        </span>
      </div>
    </el-form-item>

    <el-form-item v-else :label="t('gaConn.googleAccount')">
      <!-- OAuth isn't set up on this instance: block the connect and point the
           user to where they can fix it (or to the zero-setup alternative). -->
      <div v-if="!oauthConfigured" class="oauth-warning">
        <div class="oauth-warning-head">
          <i class="fa-solid fa-triangle-exclamation"></i>
          <span>{{ t("gaConn.oauthNotSetUp") }}</span>
        </div>
        <p class="oauth-warning-body">
          <template v-if="isEditing && initialConnection?.oauthUserEmail">
            {{ t("gaConn.oauthLinkedBefore") }}
            <strong>{{ initialConnection.oauthUserEmail }}</strong
            >{{ t("gaConn.oauthLinkedAfter") }}
          </template>
          <template v-else>{{ t("gaConn.oauthNeedsClient") }}</template>
          {{ t("gaConn.oauthFixBefore") }} <strong>{{ t("gaConn.googleOAuthPanel") }}</strong>
          {{ t("gaConn.oauthFixMiddle") }} <strong>{{ t("gaConn.serviceAccount") }}</strong
          >{{ t("gaConn.oauthFixAfter") }}
        </p>
        <div class="oauth-warning-actions">
          <el-button size="small" type="primary" @click="emit('setup-oauth')">
            <i class="fa-brands fa-google"></i>&nbsp;{{ t("gaConn.setUpGoogleOAuth") }}
          </el-button>
          <el-button size="small" @click="form.authMethod = 'service_account'">
            {{ t("gaConn.useServiceAccountInstead") }}
          </el-button>
        </div>
      </div>

      <template v-else>
        <div
          v-if="
            isEditing &&
            initialConnection?.authMethod === 'oauth' &&
            initialConnection?.oauthUserEmail
          "
          class="connected-row"
        >
          <span class="connected-pill">
            <i class="fa-solid fa-circle-check"></i>
            {{ t("gaConn.connectedAs", { email: initialConnection.oauthUserEmail }) }}
          </span>
          <el-button size="small" :loading="isConnecting" @click="handleConnect">
            <i class="fa-solid fa-rotate-right"></i>&nbsp;{{ t("gaConn.reconnect") }}
          </el-button>
        </div>
        <div v-else>
          <el-button
            type="primary"
            :loading="isConnecting"
            :disabled="!form.connectionName.trim()"
            @click="handleConnect"
          >
            <i class="fa-brands fa-google"></i>&nbsp;{{ t("gaConn.connectGoogleAccount") }}
          </el-button>
          <div class="hint-text">{{ t("gaConn.connectHint") }}</div>
        </div>
      </template>
    </el-form-item>

    <div class="form-actions">
      <el-button @click="$emit('cancel')">{{ t("common.cancel") }}</el-button>
      <el-button
        v-if="form.authMethod === 'service_account'"
        type="primary"
        :loading="isSubmitting"
        :disabled="!form.connectionName.trim()"
        @click="handleSaveServiceAccount"
      >
        {{ t("gaConn.saveConnection") }}
      </el-button>
      <el-button
        v-else-if="isEditing && initialConnection?.authMethod === 'oauth'"
        type="primary"
        :loading="isSubmitting"
        @click="handleSaveMetadata"
      >
        {{ t("common.save") }}
      </el-button>
    </div>
  </el-form>
</template>

<script setup lang="ts">
import { reactive, watch } from "vue";
import {
  ElButton,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElPopover,
  ElRadioButton,
  ElRadioGroup,
} from "element-plus";
import SetupLink from "./SetupLink.vue";
import type {
  GoogleAnalyticsAuthMethod,
  GoogleAnalyticsConnectionInterface,
  GoogleAnalyticsConnectionMetadata,
  GoogleAnalyticsServiceAccountInput,
} from "./GoogleAnalyticsConnectionTypes";
import { useI18n } from "vue-i18n";

const { t } = useI18n();

const props = defineProps<{
  initialConnection?: GoogleAnalyticsConnectionInterface;
  isEditing: boolean;
  isSubmitting: boolean;
  isConnecting: boolean;
  // Whether a Google OAuth client is configured on this instance. When false,
  // the OAuth sign-in is blocked and the user is pointed to the OAuth panel.
  oauthConfigured: boolean;
}>();

const emit = defineEmits<{
  (e: "save-metadata", metadata: GoogleAnalyticsConnectionMetadata): void;
  (e: "save-service-account", input: GoogleAnalyticsServiceAccountInput): void;
  (e: "connect-oauth", metadata: GoogleAnalyticsConnectionMetadata): void;
  (e: "setup-oauth"): void;
  (e: "open-wizard"): void;
  (e: "cancel"): void;
}>();

interface GaConnectionForm {
  connectionName: string;
  description?: string | null;
  defaultPropertyId?: string | null;
  authMethod: GoogleAnalyticsAuthMethod;
  serviceAccountKey: string;
}

// New connections default to service account — the recommended headless path.
const form = reactive<GaConnectionForm>({
  connectionName: "",
  description: "",
  defaultPropertyId: "",
  authMethod: "service_account",
  serviceAccountKey: "",
});

const metadata = (): GoogleAnalyticsConnectionMetadata => ({
  connectionName: form.connectionName,
  description: form.description,
  defaultPropertyId: form.defaultPropertyId,
});

watch(
  () => props.initialConnection,
  (value) => {
    form.connectionName = value?.connectionName ?? "";
    form.description = value?.description ?? "";
    form.defaultPropertyId = value?.defaultPropertyId ?? "";
    form.authMethod = value?.authMethod ?? "service_account";
    form.serviceAccountKey = "";
  },
  { immediate: true },
);

function handleConnect() {
  if (!form.connectionName.trim()) {
    ElMessage.error(t("gaToasts.nameRequired"));
    return;
  }
  emit("connect-oauth", metadata());
}

function handleSaveMetadata() {
  if (!form.connectionName.trim()) {
    ElMessage.error(t("gaToasts.nameRequired"));
    return;
  }
  emit("save-metadata", metadata());
}

function handleSaveServiceAccount() {
  if (!form.connectionName.trim()) {
    ElMessage.error(t("gaToasts.nameRequired"));
    return;
  }
  const key = form.serviceAccountKey.trim();
  const editingExistingSa =
    props.isEditing && props.initialConnection?.authMethod === "service_account";
  if (!key) {
    if (editingExistingSa) {
      // Blank on an existing service-account connection: keep the stored key,
      // just update the metadata.
      emit("save-metadata", metadata());
      return;
    }
    ElMessage.error(t("gaToasts.pasteJson"));
    return;
  }
  emit("save-service-account", { ...metadata(), serviceAccountKey: key });
}
</script>

<style scoped>
.hint-text {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  margin-top: var(--spacing-1);
}

.connected-row {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
  flex-wrap: wrap;
}

.connected-pill {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-2);
  padding: var(--spacing-1) var(--spacing-3);
  background: var(--color-accent-subtle, #ebf4ff);
  color: var(--color-accent, #2b6cb0);
  border-radius: var(--border-radius-full, 9999px);
  font-size: var(--font-size-sm);
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--spacing-2);
  margin-top: var(--spacing-4);
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-3);
  width: 100%;
}

.field-help-trigger {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-1);
  padding: 0;
  background: transparent;
  border: none;
  color: var(--color-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
  white-space: nowrap;
}

.field-help-trigger:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.sa-help {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  max-height: min(62vh, 560px);
  overflow-y: auto;
}

.sa-help-title {
  margin: 0 0 var(--spacing-1);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-primary);
}

.sa-help-intro {
  margin: 0 0 var(--spacing-3);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: 1.45;
}

.sa-help-steps {
  margin: 0;
  padding-left: var(--spacing-5);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-3);
}

.sa-help-steps li {
  line-height: 1.5;
}

.sa-help-note {
  display: block;
  margin-top: var(--spacing-1);
  padding-left: var(--spacing-3);
  border-left: 2px solid var(--color-success, #10b981);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: 1.45;
}

.sa-help-note i {
  color: var(--color-success, #10b981);
  margin-right: 4px;
}

.sa-help code {
  background: var(--color-background-muted);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 0.85em;
  word-break: break-word;
}

.sa-help-tip {
  display: flex;
  gap: var(--spacing-2);
  margin: var(--spacing-3) 0 0;
  padding: var(--spacing-2) var(--spacing-3);
  background: var(--color-background-muted);
  border-left: 3px solid var(--color-accent);
  border-radius: var(--border-radius-sm);
  font-size: var(--font-size-xs);
  line-height: 1.45;
}

.sa-help-tip > i {
  color: var(--color-accent);
  margin-top: 2px;
}

.sa-help-wizard-link {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-1);
  margin-top: var(--spacing-3);
  padding: 0;
  background: transparent;
  border: none;
  color: var(--color-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
}

.sa-help-wizard-link:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

/* OAuth-not-configured callout */
.oauth-warning {
  padding: var(--spacing-3);
  background: var(--color-warning-light, #fef3c7);
  border: 1px solid var(--color-warning, #f59e0b);
  border-radius: var(--border-radius-md, 8px);
}

.oauth-warning-head {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.oauth-warning-head i {
  color: var(--color-warning, #f59e0b);
}

.oauth-warning-body {
  margin: var(--spacing-2) 0 var(--spacing-3);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: 1.5;
}

.oauth-warning-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-2);
}
</style>
