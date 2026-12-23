<template>
  <div
    class="node-row"
    :class="{ 'node-row--mounted': mounted }"
    :data-testid="`catalog-node-${node.file_name}`"
    :title="mounted ? MOUNTED_TITLE : undefined"
    @click="!mounted && emit('open')"
  >
    <img :src="iconUrl" alt="" class="node-row__icon" />
    <span class="node-row__name">{{ displayName }}</span>

    <span v-if="node.environment === 'kernel'" class="status-badge status-badge--warning">
      {{ t("community.kernelBadge") }}
    </span>
    <span
      v-if="node.environment === 'kernel' && readiness"
      class="status-badge readiness-chip"
      :class="readinessChipClass"
      :title="readinessTitle"
    >
      {{ readinessLabel }}
    </span>
    <!-- The community-source chip is gone: this install has no internet, so the
         link went nowhere and read as "this node came from someone else". -->
    <el-tooltip v-if="node.source !== 'default'" :content="node.source" placement="top">
      <span class="status-badge status-badge--info source-chip">
        <i class="fa-solid fa-folder" /> {{ node.source_label }}
      </span>
    </el-tooltip>
    <el-tooltip v-if="node.error" :content="node.error" placement="top">
      <span class="node-row__broken"><i class="fa-solid fa-triangle-exclamation" /></span>
    </el-tooltip>

    <span class="node-row__intro">{{ introText }}</span>

    <div v-if="!mounted" class="node-row__actions" @click.stop>
      <button class="btn btn-sm btn-secondary" @click="emit('open')">
        <i class="fa-solid fa-pen" /> {{ t("common.open") }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
// One row of the catalog's Custom Nodes tab. Own component because
// useNodeIconUrl is a watchEffect composable and cannot be called in a v-for.
// Shares .node-row* styling with the designer browser (_node-rows.css).
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { ElTooltip } from "element-plus";
import { useNodeIconUrl } from "../../composables/useCustomNodeIcon";
import type { InstallReceipt } from "../../api/communityNodes";
import type { CatalogCustomNode } from "../../api/nodeDesigner";
import type { KernelMatchBatchSummary } from "../../types";

const { t, te } = useI18n();
const props = defineProps<{
  node: CatalogCustomNode;
  community?: InstallReceipt | null;
  readiness?: KernelMatchBatchSummary | null;
}>();

// The palette resolves a node's display name from `nodeMeta.<item>.title`; this
// list showed the raw backend name, so a localized node read English here and
// Chinese one click away. `item` is the file stem (map_area.py -> map_area).
const displayName = computed(() => {
  const stem = (props.node.file_name ?? "").replace(/\.py$/, "");
  const key = `nodeMeta.${stem}.title`;
  if (te(key)) return t(key);
  return props.node.node_name || props.node.file_name;
});

// Same source the palette reads, so a node described in Chinese in the drawer is
// not described in English three lines away.
const introText = computed(() => {
  const stem = (props.node.file_name ?? "").replace(/\.py$/, "");
  const key = `nodeMeta.${stem}.intro`;
  if (te(key)) return t(key);
  return props.node.intro || t("community.noDescription");
});

const emit = defineEmits<{ (e: "open"): void }>();

const iconUrl = useNodeIconUrl(() => props.node.node_icon);

// The Node Designer opens only nodes of the default folder, so a mounted one has no Open.
const mounted = computed(() => props.node.source !== "default");
const MOUNTED_TITLE =
  "Kept in a mounted folder, which the Node Designer does not open. It is in the Designer's palette.";

// "unknown" needs its own branch in all three: falling through to the default
// would relabel "we couldn't check" as "no matching kernel".
const readinessChipClass = computed(() => {
  if (props.readiness?.level === "full") return "status-badge--success";
  if (props.readiness?.level === "partial") return "status-badge--warning";
  if (props.readiness?.level === "unknown") return "status-badge--warning";
  return "readiness-chip--none";
});

const readinessLabel = computed(() => {
  if (props.readiness?.level === "full") return t("customNodeRow.ready");
  if (props.readiness?.level === "partial") return t("customNodeRow.needsPackages");
  if (props.readiness?.level === "unknown") return t("customNodeRow.unverified");
  return t("customNodeRow.noKernel");
});

const readinessTitle = computed(() => {
  const name = props.readiness?.best_kernel_name;
  if (props.readiness?.level === "full") return t("customNodeRow.readyHint", { name });
  if (props.readiness?.level === "partial") return t("customNodeRow.needsPackagesHint", { name });
  if (props.readiness?.level === "unknown") return t("customNodeRow.unverifiedHint");
  return t("customNodeRow.noKernelHint");
});
</script>

<style scoped>
.readiness-chip {
  white-space: nowrap;
}
.readiness-chip--none {
  background: var(--color-background-secondary);
  color: var(--color-text-secondary);
}
.node-row--mounted {
  cursor: default;
}
.source-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: default;
}
</style>
