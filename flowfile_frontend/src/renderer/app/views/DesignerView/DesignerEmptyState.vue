<template>
  <div class="designer-empty-state">
    <div class="empty-content">
      <div v-if="visibleRecents.length" class="empty-recents">
        <h4 class="recents-title">{{ t("designer.recentFlows") }}</h4>
        <ul class="recents-list">
          <li v-for="flow in visibleRecents" :key="flow.path">
            <div
              class="recent-row"
              role="button"
              tabindex="0"
              :title="flow.catalogRef || flow.path"
              @click="emit('open-recent', flow)"
              @keydown.enter="emit('open-recent', flow)"
              @keydown.space.prevent="emit('open-recent', flow)"
            >
              <i
                v-if="flow.catalogRef"
                class="fa-solid fa-folder-tree recent-icon recent-icon--catalog"
              ></i>
              <span v-else class="material-icons recent-icon">description</span>
              <span class="recent-name">{{ recentDisplayName(flow) }}</span>
              <span v-if="flow.catalogRef" class="recent-sub recent-sub--catalog">
                {{ flow.catalogRef }}
              </span>
              <span v-else-if="parentFolder(flow.path)" class="recent-sub">
                {{ parentFolder(flow.path) }}
              </span>
            </div>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import {
  recentDisplayName,
  useRecentFlows,
  type RecentFlow,
} from "../../composables/useRecentFlows";

const { t } = useI18n();

const emit = defineEmits<{
  (e: "open-recent", flow: RecentFlow): void;
}>();

const { recentFlows, reconcileWithCatalog } = useRecentFlows();

// Miniature of the Home screen's recents — full management (remove, context menu) stays there.
const recentsToShow = computed(() => recentFlows.value.slice(0, 5));

// A fresh browser profile has no recents; the catalog still knows every registered flow, so
// show those instead of an empty canvas.
const catalogFallback = ref<RecentFlow[]>([]);
const visibleRecents = computed(() =>
  recentFlows.value.length ? recentsToShow.value : catalogFallback.value,
);

const parentFolder = (path: string): string => {
  const parts = path.split(/[/\\]/).filter(Boolean);
  return parts.length > 1 ? parts[parts.length - 2] : "";
};

onMounted(() => {
  reconcileWithCatalog();
  if (recentFlows.value.length) return;
  void (async () => {
    try {
      const { CatalogApi } = await import("../../api");
      const flows = await CatalogApi.getFlows();
      catalogFallback.value = flows
        .filter((f) => f.file_exists !== false && !!f.flow_path)
        .slice(0, 5)
        .map((f) => ({
          path: f.flow_path,
          name: f.name,
          lastOpened: 0,
          catalogId: f.id,
        }));
    } catch {
      /* best-effort: an empty list just leaves the canvas blank */
    }
  })();
});
</script>

<style scoped>
/* Opaque overlay: covers the (blank) canvas and node palette so nothing
   underneath is interactive while no flow is open. Stays below the
   .switch-indicator (z-index 10) so the "Loading flow…" chip shows on top. */
.designer-empty-state {
  position: absolute;
  inset: 0;
  z-index: 5;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  background-color: var(--color-background-primary);
  overflow-y: auto;
}

.empty-content {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  max-width: 520px;
  width: 100%;
  padding: var(--spacing-10) var(--spacing-6) var(--spacing-6);
}

.empty-recents {
  width: 100%;
}

.recents-title {
  margin: 0 0 var(--spacing-2);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--color-text-muted);
}

.recents-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-2);
}

.recent-row {
  display: flex;
  align-items: center;
  gap: var(--spacing-3);
  width: 100%;
  padding: var(--spacing-2) var(--spacing-3);
  background-color: var(--color-background-primary);
  border: 1px solid var(--color-border-light);
  border-radius: var(--border-radius-md);
  cursor: pointer;
  text-align: left;
  font-family: inherit;
  transition: all var(--transition-fast);
}

.recent-row:hover {
  background-color: var(--color-background-tertiary);
  border-color: var(--color-border-secondary);
}

.recent-row:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 1px;
}

.recent-icon {
  font-size: 16px;
  color: var(--color-text-secondary);
  flex-shrink: 0;
}

.recent-icon--catalog {
  font-size: 13px;
  width: 16px;
  text-align: center;
  color: var(--color-accent);
}

.recent-name {
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text-primary);
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.recent-sub {
  flex-shrink: 0;
  max-width: 40%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}

.recent-sub--catalog {
  color: var(--color-accent);
}
</style>
