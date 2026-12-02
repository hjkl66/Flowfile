//flowfile_frontend/src/renderer/app/views/DatabaseView/DatabaseConnectionSettings.vue

<template>
  <form class="form" @submit.prevent="submitForm">
    <div class="form-grid">
      <div class="form-field">
        <label for="connection-name" class="form-label">{{ t("database.connectionName") }}</label>
        <input
          id="connection-name"
          v-model="connection.connectionName"
          type="text"
          class="form-input"
          :placeholder="t('database.namePlaceholder')"
          required
          :disabled="props.isEditing"
        />
      </div>

      <div class="form-field">
        <label for="database-type" class="form-label">{{ t("database.databaseType") }}</label>
        <select id="database-type" v-model="connection.databaseType" class="form-input" required>
          <option v-for="dialect in dialects" :key="dialect.name" :value="dialect.name">
            {{ dialect.display_name }}
          </option>
          <option
            v-for="dialect in missingDialects"
            :key="dialect.name"
            :value="dialect.name"
            disabled
          >
            {{ notInstalledLabel(dialect) }}
          </option>
        </select>
        <div
          v-for="note in installNotes"
          :key="note"
          class="form-hint"
          data-testid="dialect-install-hint"
        >
          {{ note }}
        </div>
      </div>

      <div v-if="!isFileBasedType" class="form-field">
        <label for="host" class="form-label">{{ t("database.host") }}</label>

        <input
          id="host"
          v-model="connection.host"
          type="text"
          class="form-input"
          :placeholder="t('database.hostPlaceholder')"
          required
        />
      </div>

      <div v-if="!isFileBasedType" class="form-field">
        <label for="port" class="form-label">{{ t("database.port") }}</label>

        <input
          id="port"
          v-model="connection.port"
          type="number"
          class="form-input"
          :placeholder="String(defaultPort(connection.databaseType) || 5432)"
        />
      </div>

      <div v-if="!isSnowflake" class="form-field">
        <label for="database" class="form-label">{{
          isFileBasedType ? t("database.filePath") : t("database.databaseName")
        }}</label>
        <input
          id="database"
          v-model="connection.database"
          type="text"
          class="form-input"
          :placeholder="
            isFileBasedType ? t('database.filePathPlaceholder') : t('database.databasePlaceholder')
          "
        />
      </div>

      <div v-if="!isFileBasedType" class="form-field">
        <label for="username" class="form-label">{{ t("database.username") }}</label>

        <input
          id="username"
          v-model="connection.username"
          type="text"
          class="form-input"
          :placeholder="t('database.username')"
          required
        />
      </div>

      <div v-if="!isFileBasedType" class="form-field">
        <label for="password" class="form-label">{{ t("database.password") }}</label>

        <div class="password-field">
          <input
            id="password"
            v-model="connection.password"
            :type="showPassword ? 'text' : 'password'"
            class="form-input"
            :placeholder="
              props.isEditing ? t('database.leaveBlankKeep') : t('database.passwordPlaceholder')
            "
            :required="!props.isEditing"
          />
          <button
            type="button"
            class="toggle-visibility"
            :aria-label="t('database.togglePassword')"
            @click="showPassword = !showPassword"
          >
            <i :class="showPassword ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye'"></i>
          </button>
        </div>
      </div>

      <div v-if="showServerFields" class="form-field">
        <div class="checkbox-container">
          <input
            id="ssl-enabled"
            v-model="connection.sslEnabled"
            type="checkbox"
            class="checkbox-input"
          />
          <label for="ssl-enabled" class="form-label">{{ t("database.enableSsl") }}</label>
        </div>
      </div>

      <SnowflakeConnectionFields
        v-if="isSnowflake"
        v-model="connection"
        :is-editing="props.isEditing"
        :stored-auth-method="props.initialConnection?.authMethod"
        :stored-host="props.initialConnection?.host"
        :stored-role="props.initialConnection?.role"
        :auth-methods="authMethods(connection.databaseType)"
      />
    </div>

    <div class="form-actions">
      <button
        v-if="!isFileBasedType"
        type="button"
        class="btn btn-secondary test-button"
        :disabled="isTesting || isTestingDisabled"
        @click="runTest"
      >
        {{ isTesting ? t("database.testing") : t("database.testConnection") }}
      </button>
      <button type="button" class="btn btn-secondary" @click="$emit('cancel')">
        {{ t("common.cancel") }}
      </button>
      <button type="submit" class="btn btn-primary" :disabled="!isValid || isSubmitting">
        {{ submitButtonText }}
      </button>
    </div>
    <p v-if="testResult" class="test-result" :class="testResult.ok ? 'test-ok' : 'test-fail'">
      {{ testResult.text }}
    </p>
  </form>
</template>

<script lang="ts" setup>
import { ref, computed, defineProps, defineEmits, watch, onMounted } from "vue";
import { useI18n } from "vue-i18n";
import type { FullDatabaseConnection } from "./databaseConnectionTypes";
import { useDbDialects } from "../../composables/useDbDialects";
import {
  type DbDialectInfo,
  getUnavailableDbDialects,
  installNote,
  notInstalledLabel,
} from "../../api/dbDialects";
import SnowflakeConnectionFields from "./SnowflakeConnectionFields.vue";
import {
  SNOWFLAKE,
  buildPayloadFields,
  isSnowflakeFormValid,
  snowflakeResetFields,
} from "./snowflakeConnection";
import { testUnsavedConnectionApi } from "./api";
import { translateServerMessage } from "../../i18n/serverMessages";

const props = defineProps<{
  initialConnection?: FullDatabaseConnection;
  isSubmitting?: boolean;
  isEditing?: boolean;
}>();

const emit = defineEmits<{
  (e: "submit", connection: FullDatabaseConnection): void;
  (e: "cancel"): void;
}>();

const { t } = useI18n();
const { dialects, isFileBased, defaultPort, authMethods } = useDbDialects();

const unavailableDialects = ref<DbDialectInfo[]>([]);
onMounted(async () => {
  unavailableDialects.value = await getUnavailableDbDialects();
});
const missingDialects = computed(() =>
  unavailableDialects.value.filter(
    (missing) => !dialects.value.some((dialect) => dialect.name === missing.name),
  ),
);
const installNotes = computed(() =>
  missingDialects.value.map(installNote).filter((note): note is string => note !== null),
);

const defaultConnection = (): FullDatabaseConnection => ({
  connectionName: "",
  databaseType: "postgresql",
  username: "",
  password: "",
  host: "",
  port: 5432,
  database: "",
  sslEnabled: false,
  url: "",
});

const connection = ref<FullDatabaseConnection>(
  props.initialConnection ? { ...props.initialConnection } : defaultConnection(),
);

watch(
  () => props.initialConnection,
  (newVal) => {
    if (newVal) {
      connection.value = { ...newVal };
    }
  },
);

watch(
  () => [connection.value, connection.value.databaseType] as const,
  ([current, newType], [previous, oldType]) => {
    // A replaced connection (an edit loading) keeps its fields.
    if (current !== previous || newType === oldType) return;
    if (newType === SNOWFLAKE || oldType === SNOWFLAKE) {
      Object.assign(connection.value, snowflakeResetFields());
    }
    if (isFileBased(newType) || newType === SNOWFLAKE) {
      connection.value.port = undefined;
    } else {
      const oldDefault = defaultPort(oldType);
      if (!connection.value.port || connection.value.port === oldDefault) {
        connection.value.port = defaultPort(newType);
      }
    }
  },
);

const showPassword = ref(false);

const isFileBasedType = computed(() => isFileBased(connection.value.databaseType));
const isSnowflake = computed(() => connection.value.databaseType === SNOWFLAKE);
const showServerFields = computed(() => !isFileBasedType.value && !isSnowflake.value);

const isValid = computed(() => {
  if (isSnowflake.value) {
    return isSnowflakeFormValid(connection.value, {
      isEditing: !!props.isEditing,
      storedAuthMethod: props.initialConnection?.authMethod,
      storedHost: props.initialConnection?.host,
      storedRole: props.initialConnection?.role,
    });
  }
  if (isFileBasedType.value) {
    return !!connection.value.connectionName && !!connection.value.database;
  }
  return (
    !!connection.value.connectionName &&
    !!connection.value.username &&
    (props.isEditing || !!connection.value.password) &&
    !!connection.value.host
  );
});

const submitButtonText = computed(() => {
  if (props.isSubmitting) {
    return t("common.saving");
  }
  return props.initialConnection ? t("database.updateConnection") : t("database.createConnection");
});

const submitForm = () => {
  if (isValid.value) {
    emit(
      "submit",
      isSnowflake.value
        ? { ...connection.value, ...buildPayloadFields(connection.value) }
        : connection.value,
    );
  }
};

const isTesting = ref(false);
const testResult = ref<{ ok: boolean; text: string } | null>(null);

// A stored password can be reused while editing, so an empty field only blocks a new connection.
const isTestingDisabled = computed(
  () =>
    !connection.value.host ||
    (!connection.value.password && !props.isEditing && !props.initialConnection),
);

const runTest = async () => {
  isTesting.value = true;
  testResult.value = null;
  try {
    const result = await testUnsavedConnectionApi(connection.value);
    testResult.value = result.success
      ? { ok: true, text: t("database.testOk") }
      : { ok: false, text: translateServerMessage(result.message) };
  } catch (error) {
    testResult.value = { ok: false, text: translateServerMessage(String(error)) };
  } finally {
    isTesting.value = false;
  }
};

watch(
  () => [
    connection.value.host,
    connection.value.port,
    connection.value.database,
    connection.value.username,
    connection.value.password,
    connection.value.databaseType,
    connection.value.sslEnabled,
  ],
  () => {
    testResult.value = null;
  },
);
</script>

<style scoped>
.test-button {
  margin-right: auto;
}

.test-result {
  margin: var(--spacing-2) 0 0;
  font-size: var(--font-size-sm);
  white-space: pre-wrap;
  word-break: break-word;
}

.test-ok {
  color: var(--color-success, #16a34a);
}

.test-fail {
  color: var(--color-danger, #dc2626);
}
</style>
