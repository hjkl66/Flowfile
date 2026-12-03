<template>
  <el-popover
    placement="right"
    :width="260"
    trigger="hover"
    :show-after="350"
    :disabled="!hasTooltip || !!suppressTooltip"
    popper-class="node-list-item-popover"
  >
    <template #reference>
      <div
        class="node-item"
        :class="{ 'node-item--hidden': hiddenNode }"
        :data-tutorial-node="tutorialTarget ? node.item : undefined"
        draggable="true"
        @dragstart="emit('dragstart', $event, node)"
        @contextmenu.prevent.stop="emit('contextmenu', $event, node)"
      >
        <img :src="iconUrl" :alt="displayName" class="node-image" />
        <span class="node-name">{{ displayName }}</span>
        <span class="node-trailing">
          <span v-if="favorite" class="favorite-badge" :title="t('catalogTree.favorite')">
            <el-icon><StarFilled /></el-icon>
          </span>
          <span
            v-if="node.execution_environment === 'kernel'"
            class="kernel-badge"
            :class="kernelBadgeClass"
            :title="kernelBadgeTitle"
          >
            <KernelBadgeIcon />
          </span>
        </span>
      </div>
    </template>
    <div class="node-tooltip">
      <div class="node-tooltip-title">{{ tooltipTitle }}</div>
      <!-- eslint-disable-next-line vue/no-v-html -- sanitised by renderSafeMarkdown -->
      <div v-if="introHtml" class="node-tooltip-intro" v-html="introHtml"></div>
    </div>
  </el-popover>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { StarFilled } from "@element-plus/icons-vue";
import type { NodeTemplate } from "../../types";
import { useNodeIconUrl } from "../../composables/useCustomNodeIcon";
import { readinessKey, useKernelReadiness } from "../../composables/useKernelReadiness";
import { renderSafeMarkdown } from "../../lib/markdown";
import KernelBadgeIcon from "./KernelBadgeIcon.vue";

const props = defineProps<{
  node: NodeTemplate;
  suppressTooltip?: boolean;
  favorite?: boolean;
  // Rendered inside the "Hidden nodes" group: dimmed but still draggable.
  hiddenNode?: boolean;
  // A favorited node renders twice; only its in-category copy carries the
  // data-tutorial-node hook so the tour's querySelector stays unambiguous.
  tutorialTarget?: boolean;
}>();

// Both must be declared: el-popover is the root and does not forward $attrs to
// its trigger, so an undeclared native-named listener is silently dropped.
const emit = defineEmits<{
  dragstart: [event: DragEvent, node: NodeTemplate];
  contextmenu: [event: MouseEvent, node: NodeTemplate];
}>();

// Custom-node icons come from a JWT-gated endpoint; built-in glyphs resolve
// directly. useNodeIconUrl routes both correctly (authed blob vs bundled asset).
const iconUrl = useNodeIconUrl(() => props.node.image);

const { t, te } = useI18n();

// The canvas label and palette row read the localized display name when the
// catalogue carries one; the backend's English name stays the fallback.
const displayName = computed(() => {
  const key = `nodeMeta.${props.node.item}.title`;
  return te(key) ? t(key) : props.node.name;
});

const tooltipTitle = computed(() => {
  const key = `nodeMeta.${props.node.item}.title`;
  if (te(key)) return t(key);
  return props.node.drawer_title || props.node.name;
});

// The backend ships an English intro per node; a localized entry wins over it so
// the palette tooltip follows the UI language without touching the API.
// `nodeMeta.<item>.intro` is the catalogue's own copy (it also carries the
// display title), so a node localized only there still reads in the UI language.
const introText = computed(() => {
  const introKey = `nodeIntro.${props.node.item}`;
  if (te(introKey)) return t(introKey);
  const metaKey = `nodeMeta.${props.node.item}.intro`;
  if (te(metaKey)) return t(metaKey);
  return props.node.drawer_intro ?? "";
});

const introHtml = computed(() => (introText.value ? renderSafeMarkdown(introText.value) : ""));

const hasTooltip = computed(() => !!(tooltipTitle.value || introHtml.value));

// Reads the shared readiness cache (batch-fetched once by NodeList) — no HTTP here.
const { readiness, unavailable } = useKernelReadiness();

const kernelReadiness = computed(() => {
  if (unavailable.value || props.node.execution_environment !== "kernel") return null;
  const deps = props.node.dependencies;
  if (!deps?.length) return null;
  return readiness.value[readinessKey(deps)] ?? null;
});

const kernelBadgeClass = computed(() =>
  kernelReadiness.value ? `kernel-badge--${kernelReadiness.value.level}` : "",
);

const kernelBadgeTitle = computed(() => {
  const base = t("nodeIntro.kernelBadgeBase");
  const summary = kernelReadiness.value;
  if (!summary) return base;
  if (summary.level === "full")
    return t("nodeIntro.kernelBadgeFull", { name: summary.best_kernel_name });
  if (summary.level === "partial")
    return t("nodeIntro.kernelBadgePartial", { name: summary.best_kernel_name });
  // Distinct from "none": we couldn't check, rather than checked and found nothing.
  if (summary.level === "unknown") return t("nodeIntro.kernelBadgeUnknown");
  return t("nodeIntro.kernelBadgeNone");
});
</script>

<style scoped>
.node-item {
  display: flex;
  align-items: center;
  padding: var(--spacing-2) var(--spacing-4);
  cursor: pointer;
  user-select: none;
  transition: background-color var(--transition-fast);
  border-bottom: 1px solid var(--color-border-light);
  height: 36px;
}

.node-item:hover {
  background-color: var(--color-background-tertiary);
}

.node-item--hidden {
  opacity: 0.55;
}

.node-trailing {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-1-5);
  margin-left: auto;
}

.favorite-badge {
  display: inline-flex;
  align-items: center;
  color: var(--color-warning, #f59e0b);
  font-size: var(--font-size-sm);
}

.node-image {
  width: 26px;
  height: 26px;
  margin-right: var(--spacing-3);
  flex-shrink: 0;
}

.node-name {
  font-family:
    "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC",
    var(--font-family-base);
  font-size: var(--font-size-md);
  font-weight: var(--font-weight-medium, 500);
  line-height: 1.4;
  letter-spacing: 0.01em;
  color: var(--color-text-primary);
}

.kernel-badge {
  display: inline-flex;
  align-items: center;
  color: var(--color-text-secondary);
  opacity: 0.7;
}

/* Readiness tint only — no layout change when the summary is missing. */
.kernel-badge--full {
  color: var(--color-success);
  opacity: 0.9;
}

.kernel-badge--partial {
  color: var(--color-warning);
  opacity: 0.9;
}

/* Unverifiable reads as neutral, never as the success tint. */
.kernel-badge--unknown {
  color: var(--color-text-secondary);
}

.kernel-badge--none {
  color: var(--color-text-secondary);
}

.node-tooltip-title {
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold, 600);
  color: var(--color-text-primary);
  margin-bottom: var(--spacing-1);
}

.node-tooltip-intro {
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
  line-height: 1.4;
}

.node-tooltip-intro :deep(p) {
  margin: 0 0 var(--spacing-1);
}

.node-tooltip-intro :deep(p:last-child) {
  margin-bottom: 0;
}

.node-tooltip-intro :deep(code) {
  font-family: var(--font-family-mono, monospace);
  font-size: 0.9em;
  background: var(--color-background-muted);
  padding: 0 3px;
  border-radius: 3px;
}
</style>
