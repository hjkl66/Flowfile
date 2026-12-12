<template>
  <div v-if="show" class="modal-overlay" @click="emit('close')">
    <div class="modal-container modal-large" @click.stop>
      <div class="modal-header">
        <h3 class="modal-title">
          <i class="fa-solid fa-shapes"></i>
          {{ t("nodeDesignerRef.ui.title") }}
        </h3>
        <button class="modal-close" @click="emit('close')">
          <i class="fa-solid fa-times"></i>
        </button>
      </div>
      <div ref="contentRef" class="modal-content">
        <section class="cr-quickref">
          <div class="cr-field-title">{{ t("nodeDesignerRef.ui.quickRefTitle") }}</div>
          <p class="cr-lead">
            {{ t("nodeDesignerRef.ui.quickRefLeadPrefix") }}<code>process</code
            >{{ t("nodeDesignerRef.ui.quickRefLeadSuffix") }}
          </p>
          <pre
            class="help-code"
          ><code>self.settings_schema.&lt;section&gt;.&lt;field&gt;.value</code></pre>
          <p class="cr-lead">
            {{ t("nodeDesignerRef.ui.secretsPrefix") }}<code>.secret_value</code
            >{{ t("nodeDesignerRef.ui.secretsMiddle") }}<code>.value</code
            >{{ t("nodeDesignerRef.ui.secretsSuffix") }}
          </p>
        </section>

        <div class="cr-section-label">
          <span>{{ t("nodeDesignerRef.ui.components") }}</span>
          <span class="cr-section-hint">{{
            t("nodeDesignerRef.ui.expandHint", { count: componentDocs.length })
          }}</span>
        </div>

        <CollapsibleSection
          v-for="comp in componentDocs"
          :key="comp.type"
          class="cr-entry"
          :data-cr-type="comp.type"
          :icon="comp.icon"
          :title="comp.type"
          :summary="returnsChip(comp.returns)"
          :default-open="comp.type === focusType"
        >
          <div class="cr-body">
            <div class="cr-meta">
              <span class="cr-label">{{ tr("label", comp, comp.label) }}</span>
              <span
                class="cr-badge"
                :class="comp.needsInput ? 'cr-badge--input' : 'cr-badge--muted'"
              >
                <i
                  :class="comp.needsInput ? 'fa-solid fa-plug' : 'fa-solid fa-plug-circle-xmark'"
                ></i>
                {{
                  comp.needsInput
                    ? t("nodeDesignerRef.ui.needsInput")
                    : t("nodeDesignerRef.ui.noInput")
                }}
              </span>
            </div>

            <p class="cr-what">{{ tr("whatItDoes", comp, comp.whatItDoes) }}</p>

            <div class="cr-field">
              <div class="cr-field-title">{{ t("nodeDesignerRef.ui.returns") }}</div>
              <pre class="help-code"><code>{{ returnsChip(comp.returns) }}</code></pre>
              <pre
                v-if="comp.returns.shape"
                class="help-code"
              ><code>{{ comp.returns.shape }}</code></pre>
            </div>

            <div class="cr-field">
              <div class="cr-field-title">{{ t("nodeDesignerRef.ui.configure") }}</div>
              <ul class="cr-config">
                <li v-for="p in comp.configure" :key="p.prop">
                  <code>{{ p.prop }}</code> — {{ tr(`configure.${p.prop}`, comp, p.desc) }}
                </li>
              </ul>
            </div>

            <div class="cr-field">
              <div class="cr-field-title">{{ t("nodeDesignerRef.ui.howToUse") }}</div>
              <pre class="help-code"><code>{{ comp.howToUse }}</code></pre>
            </div>

            <div class="cr-field">
              <div class="cr-field-title">{{ t("nodeDesignerRef.ui.whenToUse") }}</div>
              <p class="cr-when">{{ tr("whenToUse", comp, comp.whenToUse) }}</p>
            </div>

            <div v-if="comp.note" class="help-note">
              <i class="fa-solid fa-lightbulb"></i>
              <span>{{ tr("note", comp, comp.note) }}</span>
            </div>
          </div>
        </CollapsibleSection>
      </div>
      <div class="modal-actions">
        <button type="button" class="help-docs-link" @click="openDocs">
          <i class="fa-solid fa-book"></i>
          {{ t("nodeDesignerRef.ui.fullGuide") }}
        </button>
        <button class="btn btn-primary" @click="emit('close')">
          {{ t("nodeDesignerRef.ui.close") }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import CollapsibleSection from "../../components/common/CollapsibleSection/CollapsibleSection.vue";
import { componentDocs, returnsChip } from "./componentDocs";
import { docsUrl } from "../../lib/docsLinks";
import { desktop } from "../../../lib/desktop";
import type { ComponentType } from "./designerState";

const { t, te } = useI18n();

/** Fall back to the English catalogue text when a key is missing. */
const tr = (path: string, comp: { type: string }, fallback: string): string => {
  const key = `nodeDesignerRef.${comp.type}.${path}`;
  return te(key) ? t(key) : fallback;
};

const props = withDefaults(
  defineProps<{
    show: boolean;
    /** When set, that component's entry opens expanded and scrolls into view. */
    focusType?: ComponentType | null;
  }>(),
  { focusType: null },
);

const emit = defineEmits<{
  (e: "close"): void;
}>();

const contentRef = ref<HTMLElement>();

watch(
  () => props.show,
  (visible) => {
    if (!visible || !props.focusType) return;
    nextTick(() => {
      contentRef.value
        ?.querySelector(`[data-cr-type="${props.focusType}"]`)
        ?.scrollIntoView({ block: "start" });
    });
  },
);

const openDocs = () =>
  void desktop.openExternal(docsUrl("users/visual-editor/creating-custom-nodes.html"));
</script>

<style scoped>
.cr-quickref {
  margin-bottom: 1.25rem;
  padding-bottom: 1.25rem;
  border-bottom: 1px solid var(--color-border-primary, #e2e8f0);
}

.cr-lead {
  margin: 0.5rem 0;
  font-size: 0.875rem;
  line-height: 1.6;
  color: var(--color-text-secondary, #6c757d);
}

.cr-lead code {
  background: var(--color-background-tertiary, #f1f3f5);
  padding: 0.125rem 0.375rem;
  border-radius: 3px;
  font-family: var(--font-family-mono);
  font-size: 0.8125rem;
}

.cr-quickref .help-code {
  margin: 0.5rem 0;
}

.cr-section-label {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.25rem;
  font-size: 0.6875rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--color-text-secondary, #6b7280);
}

.cr-section-hint {
  font-weight: 500;
  text-transform: none;
  letter-spacing: 0;
  color: var(--color-text-tertiary, #718096);
}

.cr-entry {
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--color-border-light, #edf2f7);
}

.cr-entry:last-child {
  border-bottom: none;
}

/* The collapsed header shows the component class name + its return-type chip. */
.cr-entry :deep(.cs-title) {
  font-family: var(--font-family-mono);
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-text-primary, #1a1a2e);
}

.cr-entry :deep(.cs-summary) {
  font-family: var(--font-family-mono);
  font-size: 0.75rem;
  padding: 0.125rem 0.4rem;
  border-radius: 4px;
  background: var(--color-background-tertiary, #f1f3f5);
  color: var(--color-accent, #0891b2);
}

.cr-body {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
  padding-left: 1.5rem;
}

.cr-meta {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  flex-wrap: wrap;
}

.cr-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-text-primary, #1a1a2e);
}

.cr-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.125rem 0.5rem;
  border-radius: var(--border-radius-full, 9999px);
  font-size: 0.6875rem;
  font-weight: 500;
}

.cr-badge--input {
  background: var(--color-accent-subtle, #ecfeff);
  color: var(--color-accent-hover, #0e7490);
}

.cr-badge--muted {
  background: var(--color-background-secondary, #f8f9fa);
  color: var(--color-text-tertiary, #718096);
}

.cr-what {
  margin: 0;
  font-size: 0.875rem;
  line-height: 1.6;
  color: var(--color-text-secondary, #6c757d);
}

.cr-field {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.cr-field-title {
  font-size: 0.6875rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--color-text-tertiary, #718096);
}

.cr-config {
  margin: 0;
  padding-left: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.8125rem;
  line-height: 1.5;
  color: var(--color-text-secondary, #6c757d);
}

.cr-config code {
  background: var(--color-background-tertiary, #f1f3f5);
  padding: 0.0625rem 0.3rem;
  border-radius: 3px;
  font-family: var(--font-family-mono);
  font-size: 0.75rem;
  color: var(--color-text-primary, #1a1a2e);
}

.cr-when {
  margin: 0;
  font-size: 0.8125rem;
  line-height: 1.5;
  color: var(--color-text-secondary, #6c757d);
}

.help-code {
  display: block;
  background: var(--color-code-bg);
  padding: 0.75rem 1rem;
  border-radius: 6px;
  font-family: var(--font-family-mono);
  font-size: 0.8125rem;
  overflow-x: auto;
  margin: 0;
}

.help-code code {
  color: var(--color-code-text);
  white-space: pre;
}

.help-note {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.75rem;
  background: var(--color-accent-subtle, #ecfeff);
  border-radius: 6px;
  border-left: 3px solid var(--color-accent, #0891b2);
  font-size: 0.8125rem;
  line-height: 1.5;
  color: var(--color-text-secondary, #6c757d);
}

.help-note i {
  color: var(--color-accent, #0891b2);
  flex-shrink: 0;
  margin-top: 0.125rem;
}

.modal-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.help-docs-link {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0;
  font-size: 0.8125rem;
  font-family: inherit;
  color: var(--color-accent, #0891b2);
  text-decoration: none;
  background: none;
  border: none;
  cursor: pointer;
}

.help-docs-link:hover {
  text-decoration: underline;
}

/* Dark mode adjustments (mirrors ProcessCodeHelpModal). */
[data-theme="dark"] .help-note {
  background: var(--color-focus-ring-accent);
}

[data-theme="dark"] .cr-lead code,
[data-theme="dark"] .cr-config code,
[data-theme="dark"] .cr-entry :deep(.cs-summary) {
  background: var(--color-background-tertiary, #0f3460);
}
</style>
