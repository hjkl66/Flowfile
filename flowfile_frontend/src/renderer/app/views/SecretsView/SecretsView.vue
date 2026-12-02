<template>
  <div class="secret-manager-container">
    <!-- Intro / landing screen -->
    <div v-if="viewMode === 'intro'" class="secrets-intro">
      <div class="intro-header">
        <div class="intro-icon"><i class="fa-solid fa-key"></i></div>
        <div>
          <h2 class="page-title">{{ t("secrets.title") }}</h2>
          <p class="page-description">
            {{ t("secrets.description") }}
          </p>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-content">
          <div class="intro-info-box">
            <i class="fa-solid fa-shield-halved"></i>
            <div>
              <p>
                <strong>{{ t("secrets.whatAre") }}</strong>
              </p>
              <p>
                {{ t("secrets.whatAreBody") }}
              </p>
            </div>
          </div>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-content">
          <div class="intro-info-box">
            <i class="fa-solid fa-link"></i>
            <div>
              <p>
                <strong>{{ t("secrets.whereFrom") }}</strong>
              </p>
              <p>
                {{ t("secrets.whereFromBody") }}
              </p>
            </div>
          </div>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-header">
          <h3 class="card-title">{{ t("secrets.howToUse") }}</h3>
        </div>
        <div class="card-content">
          <ol class="intro-steps">
            <li>
              <strong>{{ t("secrets.step1Title") }}</strong>
              {{ t("secrets.step1BodyPrefix") }} <code>api_key</code>
              {{ t("secrets.step1BodySuffix") }}
            </li>
            <li>
              <strong>{{ t("secrets.step2Title") }}</strong>
              {{ t("secrets.step2Body") }}
            </li>
            <li>
              <strong>{{ t("secrets.step3Title") }}</strong>
              {{ t("secrets.step3Body") }}
            </li>
          </ol>
        </div>
      </div>

      <div class="intro-cta">
        <button type="button" class="btn btn-primary" @click="goToManage">
          <i class="fa-solid fa-key"></i>
          {{ t("secrets.manageSecrets") }}
          <i class="fa-solid fa-arrow-right"></i>
        </button>
        <span v-if="secrets.length > 0" class="intro-cta-hint">
          {{ t("secrets.storedCount", { count: secrets.length }) }}
        </span>
      </div>
    </div>

    <!-- Management screen -->
    <template v-else>
      <div class="manage-header mb-3">
        <button type="button" class="overview-link" @click="goToIntro">
          <i class="fa-solid fa-arrow-left"></i>
          {{ t("secrets.backToIntro") }}
        </button>
        <div>
          <h2 class="page-title">{{ t("secrets.title") }}</h2>
          <p class="page-description">
            {{ t("secrets.manageDescription") }}
          </p>
        </div>
      </div>

      <!-- Add Secret Card -->
      <div class="card mb-3">
        <div class="card-header">
          <h3 class="card-title">{{ t("secrets.addNewSecret") }}</h3>
        </div>
        <div class="card-content">
          <form class="form" @submit.prevent="handleAddSecret">
            <div class="form-grid">
              <div class="form-field">
                <label for="secret-name" class="form-label">{{ t("secrets.secretName") }}</label>
                <input
                  id="secret-name"
                  v-model="newSecret.name"
                  type="text"
                  class="form-input"
                  :placeholder="t('secrets.secretNamePlaceholder')"
                  required
                />
              </div>

              <div class="form-field">
                <label for="secret-value" class="form-label">{{ t("secrets.secretValue") }}</label>
                <div class="password-field">
                  <input
                    id="secret-value"
                    v-model="newSecret.value"
                    :type="showNewSecret ? 'text' : 'password'"
                    class="form-input"
                    :placeholder="t('secrets.secretValuePlaceholder')"
                    required
                  />
                  <button
                    type="button"
                    class="toggle-visibility"
                    :aria-label="t('secrets.toggleVisibility')"
                    @click="showNewSecret = !showNewSecret"
                  >
                    <i :class="showNewSecret ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye'"></i>
                  </button>
                </div>
              </div>
            </div>

            <div class="form-actions">
              <button
                type="submit"
                class="btn btn-primary"
                :disabled="!newSecret.name || !newSecret.value || isSubmitting"
              >
                <i class="fa-solid fa-plus"></i>
                {{ isSubmitting ? t("secrets.adding") : t("secrets.addSecret") }}
              </button>
            </div>
          </form>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-header">
          <h3 class="card-title">
            {{ t("secrets.yourSecrets", { count: filteredSecrets.length }) }}
          </h3>
          <div v-if="secrets.length > 0" class="search-container">
            <input
              v-model="searchTerm"
              type="text"
              :placeholder="t('secrets.searchPlaceholder')"
              class="search-input"
              :aria-label="t('secrets.searchSecrets')"
            />
            <i class="fa-solid fa-search search-icon"></i>
          </div>
        </div>
        <div class="card-content">
          <div v-if="isLoading" class="loading-state">
            <div class="loading-spinner"></div>
            <p>{{ t("secrets.loading") }}</p>
          </div>

          <div v-else-if="!isLoading && secrets.length === 0" class="empty-state">
            <i class="fa-solid fa-lock"></i>
            <p class="empty-state__title">{{ t("secrets.empty") }}</p>
            <p class="empty-state__subtitle">
              {{ t("secrets.emptyHint") }}
            </p>
          </div>

          <!-- Secrets List -->
          <div v-else-if="filteredSecrets.length > 0" class="secrets-list">
            <div v-for="secret in filteredSecrets" :key="secret.name" class="secret-item">
              <div class="secret-name">
                <i class="fa-solid fa-key"></i>
                <span>{{ secret.name }}</span>
                <SharedBadge :access="secret.access" />
              </div>
              <div class="secret-value">
                <input
                  type="password"
                  value="••••••••••••••••"
                  readonly
                  class="form-input"
                  :aria-label="t('secrets.maskedValue')"
                />
              </div>
              <div class="secret-actions">
                <button
                  v-if="isMultiUser && isOwned(secret) && secret.id != null"
                  type="button"
                  class="btn btn-secondary"
                  :aria-label="t('secrets.shareSecret', { name: secret.name })"
                  @click="openShare(secret)"
                >
                  <i class="fa-solid fa-share-nodes"></i>
                  <span>{{ t("database.share") }}</span>
                </button>
                <button
                  v-if="isOwned(secret)"
                  type="button"
                  class="btn btn-danger"
                  :aria-label="t('secrets.deleteSecret', { name: secret.name })"
                  @click="handleConfirmDelete(secret.name)"
                >
                  <i class="fa-solid fa-trash-alt"></i>
                  <span>{{ t("common.delete") }}</span>
                </button>
              </div>
            </div>
          </div>

          <!-- No Results State -->
          <div v-else class="empty-state">
            <i class="fa-solid fa-search"></i>
            <p>{{ t("secrets.noResults", { term: searchTerm }) }}</p>
          </div>
        </div>
      </div>
    </template>

    <ShareDialog
      v-if="shareSecret && shareSecret.id != null"
      v-model="showShareDialog"
      resource-type="secret"
      :resource-id="shareSecret.id"
      :resource-name="shareSecret.name"
      :can-manage-grants="true"
    />

    <!-- Delete Confirmation Modal -->
    <div v-if="showDeleteModal" class="modal-overlay" @click="cancelDelete">
      <div class="modal-container" @click.stop>
        <div class="modal-header">
          <h3 class="modal-title">{{ t("secrets.deleteTitle") }}</h3>
          <button class="modal-close" :aria-label="t('secrets.closeDelete')" @click="cancelDelete">
            <i class="fa-solid fa-times"></i>
          </button>
        </div>
        <div class="modal-content">
          <p>
            {{ t("database.deleteConfirmPrefix") }}
            <strong>{{ secretToDelete }}</strong
            >{{ t("database.deleteConfirmSuffix") }}
          </p>
          <p class="warning-text">
            {{ t("secrets.deleteWarning") }}
          </p>
        </div>
        <div class="modal-actions">
          <button class="btn btn-secondary" @click="cancelDelete">{{ t("common.cancel") }}</button>
          <button class="btn btn-danger-filled" :disabled="isDeleting" @click="handleDeleteSecret">
            <i v-if="isDeleting" class="fas fa-spinner fa-spin"></i>
            {{ isDeleting ? t("secrets.deleting") : t("secrets.deleteAction") }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useI18n } from "vue-i18n";
import type { Secret, SecretInput } from "./secretTypes";
import { useSecretManager } from "./useSecretManager";
import { deleteErrorMessage } from "./secretErrors";
import ShareDialog from "../../components/sharing/ShareDialog.vue";
import SharedBadge from "../../components/sharing/SharedBadge.vue";
import { useResourceSharing } from "../../composables/useResourceSharing";

const { secrets, filteredSecrets, isLoading, searchTerm, loadSecrets, addSecret, deleteSecret } =
  useSecretManager();

const { isMultiUser, isOwned } = useResourceSharing();
const { t } = useI18n();

const showShareDialog = ref(false);
const shareSecret = ref<Secret | null>(null);

const openShare = (secret: Secret) => {
  shareSecret.value = secret;
  showShareDialog.value = true;
};

// Landing screen vs. management screen. First visit always lands on the intro;
// once a user moves on (or returns to the overview) we remember their choice so
// they aren't re-greeted every time.
const VIEW_MODE_KEY = "secrets-view-mode";
type ViewMode = "intro" | "manage";
const viewMode = ref<ViewMode>(
  localStorage.getItem(VIEW_MODE_KEY) === "manage" ? "manage" : "intro",
);

const goToManage = () => {
  viewMode.value = "manage";
  localStorage.setItem(VIEW_MODE_KEY, "manage");
};

const goToIntro = () => {
  viewMode.value = "intro";
  localStorage.setItem(VIEW_MODE_KEY, "intro");
};

// Local component state
const newSecret = ref<SecretInput>({ name: "", value: "" });
const showNewSecret = ref(false);
const isSubmitting = ref(false);
const isDeleting = ref(false);
const showDeleteModal = ref(false);
const secretToDelete = ref("");

const handleAddSecret = async () => {
  if (!newSecret.value.name || !newSecret.value.value) return;

  isSubmitting.value = true;
  try {
    const secretName = await addSecret(newSecret.value);
    newSecret.value = { name: "", value: "" };
    showNewSecret.value = false;
    alert(`Secret "${secretName}" added successfully.`);
  } catch (error: any) {
    const errorMsg = error.message || "An unknown error occurred while adding the secret.";
    alert(`Error adding secret: ${errorMsg}`);
  } finally {
    isSubmitting.value = false;
  }
};

const handleConfirmDelete = (secretName: string) => {
  secretToDelete.value = secretName;
  showDeleteModal.value = true;
};

const cancelDelete = () => {
  showDeleteModal.value = false;
  secretToDelete.value = "";
};

const handleDeleteSecret = async () => {
  if (!secretToDelete.value) return;

  isDeleting.value = true;
  try {
    const nameToDelete = secretToDelete.value;
    await deleteSecret(nameToDelete);
    cancelDelete(); // Close modal and clear state
    alert(`Secret "${nameToDelete}" deleted successfully.`);
  } catch (error) {
    alert(deleteErrorMessage(error));
    cancelDelete();
  } finally {
    isDeleting.value = false;
  }
};

onMounted(() => {
  loadSecrets().catch(() => {
    alert("Failed to load secrets. Please try again.");
  });
});
</script>

<style scoped>
/* Intro / landing screen */
.secrets-intro {
  max-width: 760px;
}

.intro-header {
  display: flex;
  align-items: center;
  gap: var(--spacing-4);
  margin-bottom: var(--spacing-4);
}

.intro-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  flex-shrink: 0;
  border-radius: 50%;
  background-color: var(--color-accent-subtle);
  color: var(--color-accent);
  font-size: var(--font-size-xl);
}

.intro-info-box {
  display: flex;
  gap: var(--spacing-4);
  padding: var(--spacing-4);
  background-color: var(--color-background-muted);
  border-left: 4px solid var(--color-accent);
  border-radius: var(--border-radius-md);
}

.intro-info-box i {
  color: var(--color-accent);
  font-size: var(--font-size-2xl);
  margin-top: var(--spacing-1);
}

.intro-info-box p {
  margin: 0 0 var(--spacing-2);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.55;
}

.intro-info-box p:last-child {
  margin-bottom: 0;
}

.intro-info-box p strong {
  color: var(--color-text-primary);
}

.intro-steps {
  margin: 0;
  padding-left: var(--spacing-5);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-3);
}

.intro-steps li {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.55;
}

.intro-steps strong {
  color: var(--color-text-primary);
}

.intro-steps code {
  background: var(--color-background-muted);
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 0.85em;
}

.intro-cta {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
}

.intro-cta .btn i + span,
.intro-cta .btn .fa-arrow-right {
  margin-left: var(--spacing-1);
}

.intro-cta-hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-tertiary);
}

/* Management screen header */
.manage-header {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-2);
}

.overview-link {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-1);
  align-self: flex-start;
  padding: 0;
  background: transparent;
  border: none;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  cursor: pointer;
}

.overview-link:hover {
  color: var(--color-accent);
}

/* Override global styles to ensure horizontal layout */
.secret-item {
  display: flex;
  flex-direction: row;
  align-items: center;
  padding: var(--spacing-2) var(--spacing-4);
  background-color: var(--color-background-primary);
  border: 1px solid var(--color-border-light);
  border-radius: var(--border-radius-md);
  gap: var(--spacing-4);
}

.secret-name {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-primary);
  width: 350px;
  flex-shrink: 0;
}

.secret-name i {
  color: var(--color-accent);
}

.secret-value {
  flex: 1;
  min-width: 100px;
  max-width: 250px;
}

.secret-value .form-input {
  background-color: var(--color-background-muted);
  height: 32px;
}

.secret-actions {
  flex-shrink: 0;
  margin-left: auto;
  display: flex;
  gap: var(--spacing-2);
}
</style>
