<template>
  <div class="sidebar" :class="{ 'is-expanded': !isCollapse }">
    <div class="sidebar-search">
      <div class="footer-btn-wrapper" :data-tooltip="`Search (${searchShortcut})`">
        <button
          class="info-button"
          :aria-label="t('sidebar.search')"
          data-testid="sidebar-search"
          @click="globalSearch.open()"
        >
          <SidebarIcon icon="fa-solid fa-magnifying-glass" />
          <span class="sidebar-btn-label">{{ t("sidebar.search") }}</span>
        </button>
      </div>
    </div>
    <div class="sidebar-container">
      <menu-accordion :items="items" :is-collapse="isCollapse" />
    </div>
    <div class="sidebar-footer">
      <div v-if="currentPageHelp" class="footer-btn-wrapper" :data-tooltip="t('sidebar.pageInfo')">
        <button class="info-button" @click="showHelp = true">
          <SidebarIcon icon="fa-solid fa-circle-info" />
        </button>
      </div>
      <div class="footer-btn-wrapper" data-tooltip="Help &amp; more">
        <el-popover
          ref="morePopover"
          placement="right-end"
          :width="220"
          trigger="click"
          popper-class="sidebar-more-popover"
          :show-arrow="true"
        >
          <template #reference>
            <button class="tutorial-button">
              <SidebarIcon icon="fa-solid fa-circle-question" />
            </button>
          </template>
          <div class="sidebar-more-menu">
            <button class="sidebar-more-item" @click="handleStartTutorial">
              <span class="material-icons">school</span>
              <span>{{ t("sidebar.interactiveTutorial") }}</span>
            </button>
            <button class="sidebar-more-item" @click="handleOpenTemplates">
              <i class="fa-solid fa-layer-group"></i>
              <span>{{ t("sidebar.templates") }}</span>
            </button>
            <button class="sidebar-more-item" @click="handleOpenDocumentation">
              <i class="fa-solid fa-book"></i>
              <span>{{ t("sidebar.documentation") }}</span>
            </button>

            <button class="sidebar-more-item" @click="handleOpenPrivacy">
              <i class="fa-solid fa-shield-halved"></i>
              <span>{{ t("sidebar.privacy") }}</span>
            </button>
            <div class="sidebar-more-divider" aria-hidden="true"></div>
            <button class="sidebar-more-item" @click="openReleaseNotes">
              <i class="fa-solid fa-arrow-up-right-from-square"></i>
              <span>{{ t("sidebar.releaseNotes") }}</span>
            </button>
            <button class="sidebar-more-item" :disabled="checking" @click="handleCheckForUpdates">
              <i class="fa-solid fa-rotate"></i>
              <span>{{ t("sidebar.checkForUpdates") }}</span>
            </button>
            <p v-if="updateStatus" class="sidebar-more-status">{{ updateStatus }}</p>
            <div class="sidebar-more-divider" aria-hidden="true"></div>
            <p class="sidebar-more-group-label">{{ t("sidebar.language") }}</p>
            <button
              class="sidebar-more-item"
              :class="{ 'is-active': locale === 'gb' }"
              @click="switchLocale('gb')"
            >
              <i class="fa-solid fa-language"></i>
              <span>{{ t("sidebar.languageEnglish") }}</span>
              <span v-if="locale === 'gb'" class="material-icons sidebar-more-check">check</span>
            </button>
            <button
              class="sidebar-more-item"
              :class="{ 'is-active': locale === 'zh' }"
              @click="switchLocale('zh')"
            >
              <i class="fa-solid fa-language"></i>
              <span>{{ t("sidebar.languageChinese") }}</span>
              <span v-if="locale === 'zh'" class="material-icons sidebar-more-check">check</span>
            </button>
            <div class="sidebar-more-divider" aria-hidden="true"></div>
            <button class="sidebar-more-item" @click="toggleTheme">
              <i :class="isDark ? 'fa-solid fa-sun' : 'fa-solid fa-moon'"></i>
              <span>{{ isDark ? t("sidebar.lightMode") : t("sidebar.darkMode") }}</span>
            </button>
            <button v-if="showLogout" class="sidebar-more-item is-danger" @click="handleLogout">
              <i class="fa-solid fa-right-from-bracket"></i>
              <span>{{ t("sidebar.signOut") }}</span>
            </button>
            <p v-if="version" class="sidebar-more-version">Flowfile v{{ version }}</p>
          </div>
        </el-popover>
      </div>
      <!-- 折叠/展开：侧栏内最后一个按钮，不再压在画布上 -->
      <div
        class="footer-btn-wrapper"
        :data-tooltip="
          isCollapse
            ? t('sidebar.expandMenu', 'Expand menu')
            : t('sidebar.collapseMenu', 'Collapse menu')
        "
      >
        <button
          class="info-button sidebar-collapse-toggle"
          :aria-label="
            isCollapse
              ? t('sidebar.expandMenu', 'Expand menu')
              : t('sidebar.collapseMenu', 'Collapse menu')
          "
          data-testid="sidebar-collapse-toggle"
          @click="emit('toggle-collapse')"
        >
          <SidebarIcon
            :icon="isCollapse ? 'fa-solid fa-angles-right' : 'fa-solid fa-angles-left'"
          />
        </button>
      </div>
    </div>
    <PageHelpModal
      v-if="currentPageHelp"
      :show="showHelp"
      v-bind="currentPageHelp"
      @close="showHelp = false"
    />
    <NodeRequestDialog v-model:visible="showNodeRequest" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useI18n } from "vue-i18n";
import NavigationRoutes, { type INavigationRoute } from "./NavigationRoutes";
import MenuAccordion from "./menu/MenuAccordion.vue";
import SidebarIcon from "./menu/SidebarIcon.vue";
import { NodeRequestDialog, PageHelpModal } from "../../common";
import type { PageHelpContent } from "../../common/PageHelpModal/types";
import authService from "../../../services/auth.service";
import { desktop } from "../../../../lib/desktop";
import { DOCS_BASE_URL } from "../../../lib/docsLinks";
import { useAuthStore } from "../../../stores/auth-store";
import { useHubConnectionStore } from "../../../stores/hub-connection-store";
import { showsTab } from "../../../views/ComputeView/computeTabs";
import { useMultiUser } from "../../../composables/useMultiUser";
import { useTheme } from "../../../composables/useTheme";
import { useAppUpdate } from "../../../composables/useAppUpdate";
import { currentLocale, setLocale, type AppLocale } from "../../../i18n";
import { showsProjectTab, useProjectStore } from "../../../stores/project-store";
import { useTutorialStore } from "../../../stores/tutorial-store";
import { useGlobalSearchStore } from "../../../stores/global-search-store";
import { globalSearchShortcutLabel } from "../../../features/search/globalSearchHotkey";
import { IS_MAC } from "../../../utils/shortcuts";
import { gettingStartedTutorial } from "../../tutorial/tutorials";
import { designerHelp } from "../../../views/DesignerView/designerHelp";
import { catalogHelp } from "../../../views/CatalogView/catalogHelp";
import {
  catalogTabLocation,
  lastCatalogQuery,
  lastCatalogQueryByTab,
} from "../../../views/CatalogView/catalogLastLocation";
import { catalogSectionOfTab } from "../../../views/CatalogView/catalogTabs";
import { connectionsHelp } from "../../../views/ConnectionsView/connectionsHelp";
import { aiSettingsHelp } from "../../../views/AiSettingsView/aiSettingsHelp";
import { templatesHelp } from "../../../views/TemplatesView/templatesHelp";
import { computeHelp } from "../../../views/ComputeView/computeHelp";
import { dashboardHelp } from "../../../views/DashboardsView/dashboardHelp";
import { projectHelp } from "../../../views/ProjectView/projectHelp";

defineProps({
  isCollapse: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["toggle-collapse"]);

const { t } = useI18n();
const router = useRouter();
const route = useRoute();
const authStore = useAuthStore();
const hub = useHubConnectionStore();
const projectStore = useProjectStore();
const tutorialStore = useTutorialStore();
const globalSearch = useGlobalSearchStore();
const searchShortcut = globalSearchShortcutLabel(IS_MAC);
const { isMultiUser } = useMultiUser();
const { isDark, toggleTheme } = useTheme();

// Page help
const showHelp = ref(false);

const helpByRoute: Record<string, PageHelpContent> = {
  designer: designerHelp,
  catalog: catalogHelp,
  connections: connectionsHelp,
  ai: aiSettingsHelp,
  project: projectHelp,
  templates: templatesHelp,
  compute: computeHelp,
  "dashboard-new": dashboardHelp,
  "dashboard-edit": dashboardHelp,
  "dashboard-view": dashboardHelp,
};

const currentPageHelp = computed(() => {
  const name = route.name as string;
  if (name === "catalog" && route.query.tab === "dashboards") return dashboardHelp;
  return helpByRoute[name] ?? null;
});

watch(
  () => route.name,
  () => {
    showHelp.value = false;
  },
);

const items = computed(() => {
  const isAdmin = authStore.isAdmin;
  const isDesktopShell = authService.isInDesktopMode();
  const projectDot = projectStore.isActive ? projectStore.status : undefined;

  const visible = (entry: INavigationRoute) => {
    if ((entry.hideInElectron || entry.dockerOnly) && isDesktopShell) return false;
    if (
      entry.name === "project" &&
      !showsProjectTab(isMultiUser.value, isAdmin, projectStore.featureAvailable)
    )
      return false;
    // A workspace is a server's (docker or server mode); a pip install has none.
    if (entry.name === "workspace" && !isMultiUser.value) return false;
    return showsTab(entry, isAdmin, hub.joined);
  };
  const decorate = (entry: INavigationRoute): INavigationRoute =>
    entry.name === "project" ? { ...entry, statusDot: projectDot } : entry;

  // A catalog tab's entry reopens where that tab was left (its open table or flow).
  const currentCatalogTab =
    route.name === "catalog" ? (route.query.tab as string | undefined) : undefined;
  const byTab = lastCatalogQueryByTab.value;
  const resume = (entry: INavigationRoute): INavigationRoute =>
    entry.name === "catalog" && entry.query?.tab
      ? { ...entry, query: catalogTabLocation(entry.query.tab, currentCatalogTab, byTab) }
      : entry;

  return NavigationRoutes.routes.filter(visible).map((route) => {
    if (!route.children) return decorate(route);
    const children = route.children.filter(visible).map(decorate).map(resume);
    const parent: INavigationRoute = { ...route };
    // A child's status dot (project sync state) also shows on the collapsed rail icon.
    const statusDot = children.find((c) => c.statusDot)?.statusDot;
    if (statusDot) parent.statusDot = statusDot;
    // The catalog icon resumes the last sub-page, unless that page lives under Settings.
    const last = lastCatalogQuery.value;
    if (route.name === "catalog" && last && catalogSectionOfTab(last.tab) === "catalog") {
      parent.query = last;
    }
    // A one-child sub-menu is noise — flatten to a plain item (the page
    // defaults to the surviving tab anyway).
    return children.length > 1 ? { ...parent, children } : { ...parent, children: undefined };
  });
});

const showLogout = computed(() => !authService.isInDesktopMode());

const locale = computed<AppLocale>(() => currentLocale());
const switchLocale = (next: AppLocale) => {
  setLocale(next);
};

const handleStartTutorial = async () => {
  if (router.currentRoute.value.name !== "designer") {
    await router.push({ name: "designer" });
  }
  tutorialStore.startTutorial(gettingStartedTutorial);
};

const handleOpenTemplates = () => {
  router.push({ name: "templates" });
};

const handleOpenPrivacy = () => {
  router.push({ name: "compute", query: { tab: "privacy" } });
};

const handleOpenDocumentation = () => {
  void desktop.openExternal(DOCS_BASE_URL);
};

const morePopover = ref<{ hide: () => void } | null>(null);

const {
  version,
  checking,
  statusText: updateStatus,
  checkForUpdates,
  openReleaseNotes,
} = useAppUpdate();

async function handleCheckForUpdates() {
  // An offered release opens the prompt modal in AppLayout; get out of its way.
  if (await checkForUpdates()) morePopover.value?.hide();
}

const showNodeRequest = ref(false);
const handleRequestNode = () => {
  showNodeRequest.value = true;
};

// The native Help menu forwards its "Request a Node" item here (see menu.rs).
let stopHelpRequestNode: (() => void) | null = null;
onMounted(async () => {
  // An admin sees every entry; anyone else gets the Hub entry only where the server belongs to a hub.
  if (!authStore.isAdmin) void hub.load();
  stopHelpRequestNode = await desktop.onHelpRequestNode(handleRequestNode);
});
onBeforeUnmount(() => stopHelpRequestNode?.());

const handleLogout = async () => {
  // Store logout, not authService: per-user store state must be torn down too.
  await authStore.logout();
  router.push({ name: "login" });
};
</script>

<style lang="scss">
.sidebar {
  height: 100%;
  display: flex;
  flex-direction: column;
  position: relative;
  background-color: var(--color-background-primary);
}

/* 折叠钮：现在是页脚里的普通按钮，只保留光标与禁用态 */
.sidebar-collapse-toggle {
  cursor: pointer;
}

.sidebar-btn-label {
  display: none;
}

.sidebar-container {
  display: flex;
  flex-direction: column;
  flex: 1;
  /* A flex child defaults to min-height:auto, which lets a long menu push the
     footer off screen instead of scrolling; 0 plus overflow makes it the scroll
     box, so the last entry stays reachable. */
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior: contain;
  padding-top: var(--spacing-3);
}

.sidebar-container::-webkit-scrollbar {
  width: 8px;
}

.sidebar-container::-webkit-scrollbar-track {
  background: transparent;
}

.sidebar-container::-webkit-scrollbar-thumb {
  background: var(--color-border-secondary, var(--color-border-primary));
  border-radius: 4px;
}

.sidebar-container::-webkit-scrollbar-thumb:hover {
  background: var(--color-text-tertiary);
}

.sidebar-search {
  display: flex;
  justify-content: center;
  padding: 10px 8px 8px;
}

.sidebar-footer {
  margin-top: auto;
  padding: 8px;
  border-top: 1px solid var(--sidebar-border);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

/* Uses centralized [data-tooltip] styles from _modals.css */
.footer-btn-wrapper {
  position: relative;
}

/* 平钺按钮：无边框，40px 见方 / 8px 圆角，悬停浅灰底 */
.tutorial-button,
.info-button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  padding: 0;
  border: none;
  border-radius: 8px;
  background-color: transparent;
  color: var(--color-text-secondary);
  cursor: pointer;
  transition:
    background-color 0.15s ease,
    color 0.15s ease;
}

.tutorial-button:hover,
.info-button:hover {
  background-color: var(--color-background-tertiary);
  color: var(--color-text-primary);
}

.tutorial-button:focus-visible,
.info-button:focus-visible {
  outline: none;
  box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.3);
}

.tutorial-button .material-icons {
  font-size: 19px;
}

.info-button i {
  font-size: 17px;
}

.info-button .sidebar-icon,
.tutorial-button .sidebar-icon {
  font-size: 18px;
}

/* ===== 展开态：图标 + 文字行式布局 ===== */
.sidebar.is-expanded {
  .sidebar-search {
    justify-content: stretch;
    padding: 10px 8px 8px;
  }

  .sidebar-search .footer-btn-wrapper {
    flex: 1;
  }

  .info-button {
    width: 100%;
    height: 40px;
    justify-content: flex-start;
    gap: 10px;
    padding: 0 10px;
    border-radius: 8px;
    font-size: 14px;
  }

  .info-button i {
    width: 20px;
    flex-shrink: 0;
    text-align: center;
  }

  .info-button .sidebar-icon {
    width: 18px;
    flex-shrink: 0;
  }

  .info-button .sidebar-btn-label {
    display: inline;
    white-space: nowrap;
  }

  .sidebar-footer {
    flex-direction: row;
    justify-content: center;
    gap: 4px;
    padding: 8px;
  }

  .sidebar-footer .info-button,
  .sidebar-footer .tutorial-button {
    width: 40px;
    justify-content: center;
    padding: 0;
  }
}

.sidebar-more-menu {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-1);
}

.sidebar-more-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  width: 100%;
  padding: var(--spacing-2) var(--spacing-3);
  border: none;
  border-radius: var(--border-radius-md);
  background-color: transparent;
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  text-align: left;
  cursor: pointer;
  transition: all var(--transition-base) var(--transition-timing);
}

.sidebar-more-item:hover {
  background-color: var(--color-accent-light, rgba(59, 130, 246, 0.1));
  color: var(--color-accent);
}

.sidebar-more-item i,
.sidebar-more-item .material-icons {
  width: 18px;
  font-size: var(--font-size-base);
  color: var(--color-text-secondary);
}

.sidebar-more-item:hover i,
.sidebar-more-item:hover .material-icons {
  color: var(--color-accent);
}

.sidebar-more-item.is-danger:hover {
  background-color: var(--color-danger-light);
  color: var(--color-danger);
}

.sidebar-more-item.is-danger:hover i {
  color: var(--color-danger);
}

.sidebar-more-item:disabled {
  cursor: default;
  opacity: 0.6;
}

.sidebar-more-item:disabled:hover {
  background-color: transparent;
  color: var(--color-text-primary);
}

.sidebar-more-divider {
  height: 1px;
  margin: var(--spacing-1) var(--spacing-2);
  background-color: var(--color-border-primary);
}

.sidebar-more-heading {
  margin: 0;
  padding: var(--spacing-1) var(--spacing-3);
  font-size: var(--font-size-xs);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--color-text-muted);
}

.sidebar-more-status {
  margin: 0;
  padding: 0 var(--spacing-3) var(--spacing-1);
  font-size: var(--font-size-xs);
  color: var(--color-text-secondary);
}

.sidebar-more-group-label {
  margin: 0;
  padding: 0 var(--spacing-3) var(--spacing-1);
  font-size: var(--font-size-xs);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--color-text-muted);
}

.sidebar-more-item.is-active {
  color: var(--color-accent);
  font-weight: var(--font-weight-medium);
}

.sidebar-more-check {
  margin-left: auto;
  font-size: var(--font-size-base);
  color: var(--color-accent);
}

.sidebar-more-version {
  margin: var(--spacing-1) 0 0;
  padding: var(--spacing-1) var(--spacing-3) 0;
  border-top: 1px solid var(--color-border-primary);
  font-size: var(--font-size-xs);
  color: var(--color-text-muted);
}
</style>
