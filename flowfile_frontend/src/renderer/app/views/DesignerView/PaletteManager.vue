<template>
  <el-drawer
    :model-value="modelValue"
    :title="t('paletteManager.title')"
    direction="rtl"
    size="720px"
    :with-header="true"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <p class="pm-intro">{{ t("paletteManager.intro") }}</p>

    <div class="pm-body">
      <!-- Groups -->
      <section class="pm-column">
        <h3 class="pm-heading">
          {{ t("paletteManager.groups") }}
          <span class="pm-hint">{{ t("paletteManager.dragHint") }}</span>
        </h3>
        <ul class="pm-list">
          <li
            v-for="(group, index) in groups"
            :key="group.key"
            class="pm-row"
            :class="{ selected: group.key === activeKey, dragging: dragGroup === index }"
            draggable="true"
            @dragstart="dragGroup = index"
            @dragover.prevent
            @drop="dropGroup(index)"
            @dragend="dragGroup = null"
            @click="activeKey = group.key"
          >
            <span class="material-icons pm-grip">drag_indicator</span>
            <span class="pm-name">{{ groupLabel(group) }}</span>
            <span class="pm-count">{{ group.nodes.length }}</span>
          </li>
        </ul>
      </section>

      <!-- Operators of the selected group -->
      <section class="pm-column">
        <h3 class="pm-heading">
          {{ t("paletteManager.operators") }}
          <span class="pm-hint">{{ activeGroupLabel }}</span>
        </h3>
        <p v-if="!activeGroup" class="pm-empty">{{ t("paletteManager.pickGroup") }}</p>
        <p v-else-if="activeGroup.nodes.length === 0" class="pm-empty">
          {{ t("paletteManager.empty") }}
        </p>
        <ul v-else class="pm-list">
          <li
            v-for="(node, index) in activeGroup.nodes"
            :key="node.item"
            class="pm-row pm-row--node"
            :class="{ dragging: dragNode === index }"
            draggable="true"
            @dragstart="dragNode = index"
            @dragover.prevent
            @drop="dropNode(index)"
            @dragend="dragNode = null"
          >
            <span class="material-icons pm-grip">drag_indicator</span>
            <span class="pm-name" :class="{ off: isHidden(node.item) }">{{ nodeName(node) }}</span>
            <button
              type="button"
              class="pm-toggle"
              :class="{ on: isFavorite(node.item) }"
              :title="
                isFavorite(node.item)
                  ? t('palette.removeFromFavorites')
                  : t('palette.addToFavorites')
              "
              @click.stop="toggleFav(node.item)"
            >
              <span class="material-icons">{{
                isFavorite(node.item) ? "star" : "star_border"
              }}</span>
            </button>
            <button
              type="button"
              class="pm-toggle"
              :class="{ on: !isHidden(node.item) }"
              :title="isHidden(node.item) ? t('palette.unhideNode') : t('palette.hideNode')"
              @click.stop="toggleHid(node.item)"
            >
              <span class="material-icons">{{
                isHidden(node.item) ? "visibility_off" : "visibility"
              }}</span>
            </button>
            <el-select
              :model-value="nodeGroupOf(node)"
              size="small"
              class="pm-move"
              :title="t('paletteManager.moveTo')"
              @change="moveNodeTo(node.item, $event as string)"
              @click.stop
            >
              <el-option
                v-for="option in groupOptions"
                :key="option"
                :label="groupLabelOf(option)"
                :value="option"
              />
            </el-select>
          </li>
        </ul>
      </section>
    </div>

    <template #footer>
      <div class="pm-footer">
        <span v-if="teamNote" class="pm-team-note">{{ teamNote }}</span>
        <el-button size="small" :disabled="!dirty" @click="reset">{{
          t("paletteManager.reset")
        }}</el-button>
        <el-button size="small" :loading="publishing" @click="publish">{{
          t("paletteManager.publishTeam")
        }}</el-button>
        <el-button v-if="teamLayout" size="small" :loading="publishing" @click="clearTeam">{{
          t("paletteManager.clearTeam")
        }}</el-button>
        <el-button size="small" type="primary" @click="emit('update:modelValue', false)">
          {{ t("paletteManager.done") }}
        </el-button>
      </div>
    </template>
  </el-drawer>
</template>

<script setup lang="ts">
// Palette manager: arrange the palette without touching the node files — the
// order of the groups, the order inside a group, and which group an operator sits
// in. Everything lands in this browser's layout overlay.
import { computed, ref } from "vue";
import { ElMessage } from "element-plus";
import { useI18n } from "vue-i18n";
import type { NodeTemplate } from "../../types";
import {
  BUILTIN_GROUPS,
  FAVORITES_GROUP_KEY,
  HIDDEN_GROUP_KEY,
  buildPaletteGroups,
} from "./usePaletteGroups";
import type { PaletteGroup } from "./usePaletteGroups";
import {
  clearPersonalLayout,
  clearTeamLayout,
  hasPaletteLayout,
  paletteLayout,
  publishTeamLayout,
  savePaletteLayout,
  teamLayout,
  teamLayoutMeta,
} from "./usePaletteLayout";
import { useNodes } from "./useNodes";
import {
  paletteFavorites,
  paletteHidden,
  togglePaletteFavorite,
  togglePaletteHidden,
} from "./usePalettePreferences";

defineProps<{ modelValue: boolean }>();
const emit = defineEmits<(e: "update:modelValue", value: boolean) => void>();

const { t, te } = useI18n();
const { nodes } = useNodes();
const publishing = ref(false);

const activeKey = ref<string | null>(null);
const dragGroup = ref<number | null>(null);
const dragNode = ref<number | null>(null);

// The palette as it shows today, minus the two synthetic groups.
const groups = computed<PaletteGroup[]>(() =>
  buildPaletteGroups(nodes.value, {}).filter(
    (g) => g.key !== FAVORITES_GROUP_KEY && g.key !== HIDDEN_GROUP_KEY,
  ),
);

const activeGroup = computed(
  () => groups.value.find((g) => g.key === activeKey.value) ?? groups.value[0] ?? null,
);

const activeGroupLabel = computed(() => (activeGroup.value ? groupLabel(activeGroup.value) : ""));

/** Every group key an operator can be moved to. */
const groupOptions = computed<string[]>(() => {
  const keys = [...BUILTIN_GROUPS.map((g) => g.key), ...groups.value.map((g) => g.key)];
  return [...new Set(keys)];
});

const dirty = computed(() => hasPaletteLayout());

/** "Team layout saved by …" when one exists, so the admin knows what is shared. */
const teamNote = computed(() => {
  if (!teamLayout.value) return "";
  const at = teamLayoutMeta.value.updatedAt;
  return at
    ? t("paletteManager.teamNote", { time: new Date(at).toLocaleString() })
    : t("paletteManager.teamNoteNoTime");
});

function groupLabel(group: PaletteGroup): string {
  if (group.labelKey) return t(group.labelKey);
  if (group.isDynamic && te(`palette.customGroups.${group.key}`)) {
    return t(`palette.customGroups.${group.key}`);
  }
  return group.label;
}

function groupLabelOf(key: string): string {
  const builtin = te(`palette.groups.${key}`);
  if (builtin) return t(`palette.groups.${key}`);
  const found = groups.value.find((g) => g.key === key);
  return found ? groupLabel(found) : key;
}

const isFavorite = (item: string): boolean => paletteFavorites.value.has(item);
const isHidden = (item: string): boolean => paletteHidden.value.has(item);
const toggleFav = togglePaletteFavorite;
const toggleHid = togglePaletteHidden;

function nodeName(node: NodeTemplate): string {
  // Same rule as a palette row: the catalogue's display name when it has one,
  // the backend's English name otherwise (a custom node's title is in the
  // catalogue too, so this must not branch on custom_node).
  const key = `nodeMeta.${node.item}.title`;
  return te(key) ? t(key) : node.name;
}

function nodeGroupOf(node: NodeTemplate): string {
  return paletteLayout.value.nodeGroup[node.item] ?? node.node_group ?? "custom";
}

function current(): typeof paletteLayout.value {
  return {
    groupOrder: [...paletteLayout.value.groupOrder],
    nodeOrder: { ...paletteLayout.value.nodeOrder },
    nodeGroup: { ...paletteLayout.value.nodeGroup },
  };
}

function commitGroupOrder(list: string[]): void {
  const next = current();
  next.groupOrder = list;
  savePaletteLayout(next);
}

function dropGroup(target: number): void {
  if (dragGroup.value === null || dragGroup.value === target) return;
  const list = groups.value.map((g) => g.key);
  const [moved] = list.splice(dragGroup.value, 1);
  list.splice(target, 0, moved);
  commitGroupOrder(list);
  dragGroup.value = null;
}

function dropNode(target: number): void {
  const group = activeGroup.value;
  if (!group || dragNode.value === null || dragNode.value === target) return;
  const list = group.nodes.map((n) => n.item);
  const [moved] = list.splice(dragNode.value, 1);
  list.splice(target, 0, moved);
  const next = current();
  next.nodeOrder[group.key] = list;
  savePaletteLayout(next);
  dragNode.value = null;
}

function moveNodeTo(item: string, key: string): void {
  const next = current();
  if (key) next.nodeGroup[item] = key;
  else delete next.nodeGroup[item];
  savePaletteLayout(next);
}

function reset(): void {
  clearPersonalLayout();
  activeKey.value = null;
}

/** Save this arrangement for everyone on the install (admin only). */
async function publish(): Promise<void> {
  publishing.value = true;
  try {
    await publishTeamLayout(current());
    ElMessage.success(t("paletteManager.published"));
  } catch {
    ElMessage.error(t("paletteManager.publishFailed"));
  } finally {
    publishing.value = false;
  }
}

async function clearTeam(): Promise<void> {
  publishing.value = true;
  try {
    await clearTeamLayout();
    ElMessage.success(t("paletteManager.clearedTeam"));
  } catch {
    ElMessage.error(t("paletteManager.publishFailed"));
  } finally {
    publishing.value = false;
  }
}
</script>

<style scoped>
.pm-intro {
  margin: 0 0 14px;
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.6;
}

.pm-body {
  display: grid;
  grid-template-columns: 1fr 1.2fr;
  gap: 16px;
  min-height: 0;
}

.pm-column {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.pm-heading {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.pm-hint {
  font-size: 11px;
  font-weight: 400;
  color: var(--color-text-muted);
}

.pm-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 4px;
  overflow-y: auto;
  max-height: calc(100vh - 260px);
}

.pm-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 1px solid var(--color-border-light);
  border-radius: 6px;
  background: var(--color-background-primary);
  cursor: pointer;
  user-select: none;
}

.pm-row:hover {
  border-color: var(--color-border-secondary, var(--color-border-light));
  background: var(--color-background-hover);
}

.pm-row.selected {
  border-color: var(--color-primary);
  background: var(--color-accent-subtle);
}

.pm-row.dragging {
  opacity: 0.45;
}

.pm-row--node {
  cursor: grab;
}

.pm-grip {
  font-size: 16px;
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.pm-name {
  flex: 1;
  min-width: 0;
  font-size: 12.5px;
  color: var(--color-text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pm-count {
  font-size: 11px;
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.pm-move {
  width: 116px;
  flex-shrink: 0;
}

.pm-name.off {
  color: var(--color-text-muted);
  text-decoration: line-through;
}

.pm-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: none;
  background: none;
  border-radius: 4px;
  color: var(--color-text-muted);
  cursor: pointer;
  flex-shrink: 0;
}

.pm-toggle:hover {
  background: var(--color-background-hover);
  color: var(--color-text-primary);
}

.pm-toggle.on {
  color: var(--color-primary);
}

.pm-toggle .material-icons {
  font-size: 16px;
}

.pm-empty {
  margin: 0;
  padding: 18px 0;
  text-align: center;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.pm-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.pm-team-note {
  margin-right: auto;
  font-size: 11px;
  color: var(--color-text-muted);
}
</style>
