<template>
  <div
    class="node-row"
    :class="{ 'node-row--current': isCurrent }"
    :data-testid="`node-card-${node.file_name}`"
    @click="emit('edit', node.file_name)"
  >
    <img :src="iconUrl" alt="" class="node-row__icon" />
    <span class="node-row__name">{{ node.node_name || node.file_name }}</span>

    <span v-if="isCurrent" class="status-badge status-badge--info">
      {{ t("nodeDesigner.editing") }}
    </span>
    <span v-if="node.environment === 'kernel'" class="status-badge status-badge--warning">
      {{ t("community.kernelBadge") }}
    </span>
    <el-tooltip
      v-if="community"
      :content="t('customNodeRow.communitySource', { version: community.version })"
      placement="top"
    >
      <button class="status-badge status-badge--success community-chip" @click.stop="openSource">
        {{ t("customNodeRow.community") }}
        <i class="fa-solid fa-arrow-up-right-from-square" />
      </button>
    </el-tooltip>
    <span v-if="node.error" class="node-row__broken" :title="t('nodeDesigner.failedToLoad')">
      <i class="fa-solid fa-triangle-exclamation" />
    </span>

    <span class="node-row__intro">{{ node.intro || t("nodeDesigner.noDescription") }}</span>

    <div class="node-row__actions" @click.stop>
      <button
        class="btn btn-sm btn-secondary"
        :title="t('common.edit')"
        :data-testid="`node-edit-${node.file_name}`"
        @click="emit('edit', node.file_name)"
      >
        <i class="fa-solid fa-pen" /> {{ t("common.edit") }}
      </button>
      <el-tooltip :content="t('nodeDesigner.duplicate')" placement="top">
        <button class="btn btn-sm btn-icon btn-ghost" @click="emit('duplicate', node.file_name)">
          <i class="fa-solid fa-copy" />
        </button>
      </el-tooltip>
      <el-tooltip :content="t('nodeDesigner.viewCode')" placement="top">
        <button class="btn btn-sm btn-icon btn-ghost" @click="emit('view', node.file_name)">
          <i class="fa-solid fa-code" />
        </button>
      </el-tooltip>
      <el-tooltip :content="t('common.delete')" placement="top">
        <button
          class="btn btn-sm btn-icon btn-ghost btn-danger"
          @click="emit('delete', node.file_name)"
        >
          <i class="fa-solid fa-trash" />
        </button>
      </el-tooltip>
    </div>
  </div>
</template>

<script setup lang="ts">
// One row of the custom-node browser. Its own component because useNodeIconUrl
// is a watchEffect composable and cannot be called inside a v-for.
import { useI18n } from "vue-i18n";
import { ElTooltip } from "element-plus";
import { useNodeIconUrl } from "../../composables/useCustomNodeIcon";
import { communityNodeSourceUrl, type InstallReceipt } from "../../api/communityNodes";
import { desktop } from "../../../lib/desktop";
import type { CustomNodeInfo } from "./types";

const { t } = useI18n();

const props = defineProps<{
  node: CustomNodeInfo;
  isCurrent: boolean;
  community?: InstallReceipt | null;
}>();

const emit = defineEmits<{
  (e: "edit", fileName: string): void;
  (e: "duplicate", fileName: string): void;
  (e: "view", fileName: string): void;
  (e: "delete", fileName: string): void;
}>();

const iconUrl = useNodeIconUrl(() => props.node.node_icon);

function openSource() {
  if (props.community) void desktop.openExternal(communityNodeSourceUrl(props.community.node_id));
}
</script>

<!-- Row layout is shared with the catalog's Custom Nodes tab: styles/components/_node-rows.css -->
