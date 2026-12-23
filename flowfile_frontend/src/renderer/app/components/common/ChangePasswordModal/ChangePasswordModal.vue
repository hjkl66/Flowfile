<template>
  <Teleport to="body">
    <div v-if="show" class="modal-overlay" @click.self="handleBackdropClick">
      <div class="modal-container">
        <div class="modal-header">
          <h3 class="modal-title">
            <i class="fa-solid fa-key"></i>
            {{ isForced ? t("changePassword.forcedTitle") : t("changePassword.title") }}
          </h3>
          <button
            v-if="!isForced"
            class="modal-close"
            :aria-label="t('common.close')"
            @click="close"
          >
            <i class="fa-solid fa-times"></i>
          </button>
        </div>

        <div class="modal-content">
          <p v-if="isForced" class="warning-text">{{ t("changePassword.forcedNotice") }}</p>

          <form class="form" @submit.prevent="handleSubmit">
            <div class="form-field">
              <label for="current-password" class="form-label">{{
                t("changePassword.current")
              }}</label>
              <div class="password-field">
                <input
                  id="current-password"
                  v-model="formData.currentPassword"
                  :type="showCurrentPassword ? 'text' : 'password'"
                  class="form-input"
                  :class="{ 'is-error': errors.currentPassword }"
                  :placeholder="t('changePassword.currentPlaceholder')"
                  required
                />
                <button
                  type="button"
                  class="toggle-visibility"
                  :aria-label="t('changePassword.toggleVisibility')"
                  @click="showCurrentPassword = !showCurrentPassword"
                >
                  <i :class="showCurrentPassword ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye'"></i>
                </button>
              </div>
              <span v-if="errors.currentPassword" class="form-error">{{
                errors.currentPassword
              }}</span>
            </div>

            <div class="form-field">
              <label for="new-password" class="form-label">{{ t("changePassword.new") }}</label>
              <div class="password-field">
                <input
                  id="new-password"
                  v-model="formData.newPassword"
                  :type="showNewPassword ? 'text' : 'password'"
                  class="form-input"
                  :class="{ 'is-error': errors.newPassword }"
                  :placeholder="t('changePassword.newPlaceholder')"
                  required
                />
                <button
                  type="button"
                  class="toggle-visibility"
                  :aria-label="t('changePassword.toggleVisibility')"
                  @click="showNewPassword = !showNewPassword"
                >
                  <i :class="showNewPassword ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye'"></i>
                </button>
              </div>
              <span v-if="errors.newPassword" class="form-error">{{ errors.newPassword }}</span>
              <ul v-if="hasPasswordRules" class="password-requirements">
                <li
                  v-if="passwordRequirements.min_length > 1"
                  :class="{ valid: passwordChecks.minLength }"
                >
                  <i
                    :class="passwordChecks.minLength ? 'fa-solid fa-check' : 'fa-solid fa-times'"
                  ></i>
                  {{ t("changePassword.ruleLength", { min: passwordRequirements.min_length }) }}
                </li>
                <li
                  v-if="passwordRequirements.require_number"
                  :class="{ valid: passwordChecks.hasNumber }"
                >
                  <i
                    :class="passwordChecks.hasNumber ? 'fa-solid fa-check' : 'fa-solid fa-times'"
                  ></i>
                  {{ t("changePassword.ruleNumber") }}
                </li>
                <li
                  v-if="passwordRequirements.require_special"
                  :class="{ valid: passwordChecks.hasSpecial }"
                >
                  <i
                    :class="passwordChecks.hasSpecial ? 'fa-solid fa-check' : 'fa-solid fa-times'"
                  ></i>
                  {{ t("changePassword.ruleSpecial") }}
                </li>
              </ul>
            </div>

            <div class="form-field">
              <label for="confirm-password" class="form-label">{{
                t("changePassword.confirm")
              }}</label>
              <div class="password-field">
                <input
                  id="confirm-password"
                  v-model="formData.confirmPassword"
                  :type="showConfirmPassword ? 'text' : 'password'"
                  class="form-input"
                  :class="{ 'is-error': errors.confirmPassword }"
                  :placeholder="t('changePassword.confirmPlaceholder')"
                  required
                />
                <button
                  type="button"
                  class="toggle-visibility"
                  :aria-label="t('changePassword.toggleVisibility')"
                  @click="showConfirmPassword = !showConfirmPassword"
                >
                  <i :class="showConfirmPassword ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye'"></i>
                </button>
              </div>
              <span v-if="errors.confirmPassword" class="form-error">{{
                errors.confirmPassword
              }}</span>
            </div>

            <div v-if="serverError" class="form-field">
              <div class="warning-text">{{ serverError }}</div>
            </div>
          </form>
        </div>

        <div class="modal-actions">
          <button v-if="!isForced" class="btn btn-secondary" @click="close">
            {{ t("common.cancel") }}
          </button>
          <button
            class="btn btn-primary"
            :disabled="isSubmitting || !isFormValid"
            @click="handleSubmit"
          >
            <i v-if="isSubmitting" class="fa-solid fa-spinner fa-spin"></i>
            {{ isSubmitting ? t("changePassword.changing") : t("changePassword.title") }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useI18n } from "vue-i18n";
import axios from "axios";
import userService, { type PasswordRequirements } from "../../../services/user.service";

const props = defineProps<{
  show: boolean;
  isForced?: boolean;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "success"): void;
}>();

const formData = ref({
  currentPassword: "",
  newPassword: "",
  confirmPassword: "",
});

const errors = ref({
  currentPassword: "",
  newPassword: "",
  confirmPassword: "",
});

const showCurrentPassword = ref(false);
const showNewPassword = ref(false);
const showConfirmPassword = ref(false);
const isSubmitting = ref(false);
const { t } = useI18n();
const serverError = ref("");

const passwordRequirements = ref<PasswordRequirements>({
  min_length: 1,
  require_number: false,
  require_special: false,
});

const loadPasswordRequirements = async () => {
  try {
    passwordRequirements.value = await userService.getPasswordRequirements();
  } catch (error) {
    console.error("Failed to load password requirements:", error);
  }
};

const passwordChecks = computed(() => {
  const password = formData.value.newPassword;
  return {
    minLength: password.length >= passwordRequirements.value.min_length,
    hasNumber: /\d/.test(password),
    hasSpecial: /[!@#$%^&*()_+\-=[\]{}|;:,.<>?]/.test(password),
  };
});

const isPasswordValid = computed(() => {
  const requirements = passwordRequirements.value;
  return (
    passwordChecks.value.minLength &&
    (!requirements.require_number || passwordChecks.value.hasNumber) &&
    (!requirements.require_special || passwordChecks.value.hasSpecial)
  );
});

const hasPasswordRules = computed(() => {
  const requirements = passwordRequirements.value;
  return requirements.min_length > 1 || requirements.require_number || requirements.require_special;
});

const isFormValid = computed(() => {
  return (
    formData.value.currentPassword.length > 0 &&
    isPasswordValid.value &&
    formData.value.confirmPassword === formData.value.newPassword
  );
});

watch(
  () => props.show,
  (newVal) => {
    if (newVal) {
      resetForm();
      loadPasswordRequirements();
    }
  },
);

const resetForm = () => {
  formData.value = { currentPassword: "", newPassword: "", confirmPassword: "" };
  errors.value = { currentPassword: "", newPassword: "", confirmPassword: "" };
  showCurrentPassword.value = false;
  showNewPassword.value = false;
  showConfirmPassword.value = false;
  serverError.value = "";
};

const validateForm = (): boolean => {
  errors.value = { currentPassword: "", newPassword: "", confirmPassword: "" };
  let isValid = true;

  if (!formData.value.currentPassword) {
    errors.value.currentPassword = t("changePassword.errCurrentRequired");
    isValid = false;
  }

  if (!formData.value.newPassword) {
    errors.value.newPassword = t("changePassword.errNewRequired");
    isValid = false;
  } else if (!isPasswordValid.value) {
    errors.value.newPassword = t("changePassword.errRequirements");
    isValid = false;
  }

  if (!formData.value.confirmPassword) {
    errors.value.confirmPassword = t("changePassword.errConfirmRequired");
    isValid = false;
  } else if (formData.value.confirmPassword !== formData.value.newPassword) {
    errors.value.confirmPassword = t("changePassword.errMismatch");
    isValid = false;
  }

  return isValid;
};

const handleSubmit = async () => {
  if (!validateForm()) return;

  isSubmitting.value = true;
  serverError.value = "";

  try {
    await axios.post("/auth/users/me/change-password", {
      current_password: formData.value.currentPassword,
      new_password: formData.value.newPassword,
    });

    emit("success");
    close();
  } catch (error: unknown) {
    const axiosError = error as { response?: { data?: { detail?: string } } };
    serverError.value = axiosError.response?.data?.detail || "Failed to change password";
  } finally {
    isSubmitting.value = false;
  }
};

const handleBackdropClick = () => {
  if (!props.isForced) {
    close();
  }
};

const close = () => {
  if (!props.isForced) {
    emit("close");
  }
};
</script>

<style scoped>
/* Use global styles from _modals.css and _forms.css */
/* Only add component-specific styles here */

.modal-title i {
  margin-right: var(--spacing-2);
  color: var(--color-accent);
}

.form {
  margin-top: var(--spacing-2);
}

.password-requirements {
  list-style: none;
  padding: 0;
  margin: var(--spacing-2) 0 0 0;
  font-size: var(--font-size-xs);
}

.password-requirements li {
  display: flex;
  align-items: center;
  gap: var(--spacing-1);
  padding: var(--spacing-1) 0;
  color: var(--color-text-secondary);
}

.password-requirements li i {
  width: 14px;
  color: var(--color-danger);
}

.password-requirements li.valid {
  color: var(--color-success);
}

.password-requirements li.valid i {
  color: var(--color-success);
}
</style>
