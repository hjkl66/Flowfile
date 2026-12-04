<template>
  <el-menu
    :default-active="activeIndex"
    class="el-menu-vertical-demo"
    :collapse="isCollapse"
    router
  >
    <template v-for="(routeItem, idx) in items" :key="idx">
      <!-- Regular menu items (no children) -->
      <el-menu-item
        v-if="!routeItem.children"
        :index="routeItem.name"
        :route="
          routeItem.query
            ? { name: routeItem.name, query: routeItem.query }
            : { name: routeItem.name }
        "
        :disabled="routeItem.disabled"
      >
        <span class="nav-icon">
          <SidebarIcon :icon="routeItem.meta?.icon" />
          <span
            v-if="routeItem.statusDot"
            class="nav-status-dot"
            :class="`is-${routeItem.statusDot}`"
          ></span>
        </span>
        <template #title>
          <span>{{ t(routeItem.displayName) }}</span>
        </template>
      </el-menu-item>

      <!-- Items with children -->
      <el-sub-menu v-else :index="itemKey(routeItem)" popper-class="sidebar-submenu-popper">
        <template #title>
          <!-- A div, not a span: Element hides every span in a collapsed sub-menu title. -->
          <div class="nav-icon" @click="handleParentClick(routeItem)">
            <SidebarIcon :icon="routeItem.meta?.icon" />
            <i
              v-if="routeItem.statusDot"
              class="nav-status-dot"
              :class="`is-${routeItem.statusDot}`"
            ></i>
          </div>
          <span @click="handleParentClick(routeItem)">{{ t(routeItem.displayName) }}</span>
          <i
            v-if="isCollapse"
            class="submenu-caret fa-solid fa-angle-right"
            @click="handleParentClick(routeItem)"
          ></i>
        </template>

        <template
          v-for="section in childSections(routeItem)"
          :key="section.key ?? `${itemKey(routeItem)}-ungrouped`"
        >
          <el-menu-item-group v-if="!section.labelKey" :title="t(routeItem.displayName)">
            <template v-for="child in section.children" :key="itemKey(child)">
              <el-sub-menu
                v-if="child.children"
                :index="itemKey(child)"
                popper-class="sidebar-submenu-popper"
              >
                <template #title>
                  <span class="nav-icon" @click="handleParentClick(child)">
                    <SidebarIcon :icon="child.meta?.icon" />
                  </span>
                  <span @click="handleParentClick(child)">{{ t(child.displayName) }}</span>
                </template>
                <el-menu-item
                  v-for="leaf in child.children"
                  :key="itemKey(leaf)"
                  :index="itemKey(leaf)"
                  :route="leaf.query ? { name: leaf.name, query: leaf.query } : { name: leaf.name }"
                  :disabled="leaf.disabled"
                >
                  <span class="nav-icon">
                    <SidebarIcon :icon="leaf.meta?.icon" />
                  </span>
                  <template #title>
                    <span>{{ t(leaf.displayName) }}</span>
                  </template>
                </el-menu-item>
              </el-sub-menu>
              <el-menu-item
                v-else
                :index="itemKey(child)"
                :route="
                  child.query ? { name: child.name, query: child.query } : { name: child.name }
                "
                :disabled="child.disabled"
              >
                <span class="nav-icon">
                  <SidebarIcon :icon="child.meta?.icon" />
                  <span
                    v-if="child.statusDot"
                    class="nav-status-dot"
                    :class="`is-${child.statusDot}`"
                  ></span>
                </span>
                <template #title>
                  <span>{{ t(child.displayName) }}</span>
                </template>
              </el-menu-item>
            </template>
          </el-menu-item-group>
          <div v-else class="menu-group">
            <button
              type="button"
              class="menu-group-header"
              :aria-expanded="!isGroupCollapsed(itemKey(routeItem), section.key)"
              @click="toggleGroup(itemKey(routeItem), section.key)"
            >
              <span>{{ t(section.labelKey) }}</span>
              <i
                class="fa-solid fa-chevron-down menu-group-chevron"
                :class="{ 'is-collapsed': isGroupCollapsed(itemKey(routeItem), section.key) }"
              ></i>
            </button>
            <el-collapse-transition>
              <div v-show="!isGroupCollapsed(itemKey(routeItem), section.key)">
                <template v-for="child in section.children" :key="itemKey(child)">
                  <el-sub-menu
                    v-if="child.children"
                    :index="itemKey(child)"
                    popper-class="sidebar-submenu-popper"
                  >
                    <template #title>
                      <span class="nav-icon" @click="handleParentClick(child)">
                        <SidebarIcon :icon="child.meta?.icon" />
                      </span>
                      <span @click="handleParentClick(child)">{{ t(child.displayName) }}</span>
                    </template>
                    <el-menu-item
                      v-for="leaf in child.children"
                      :key="itemKey(leaf)"
                      :index="itemKey(leaf)"
                      :route="
                        leaf.query ? { name: leaf.name, query: leaf.query } : { name: leaf.name }
                      "
                      :disabled="leaf.disabled"
                    >
                      <span class="nav-icon">
                        <SidebarIcon :icon="leaf.meta?.icon" />
                      </span>
                      <template #title>
                        <span>{{ t(leaf.displayName) }}</span>
                      </template>
                    </el-menu-item>
                  </el-sub-menu>
                  <el-menu-item
                    v-else
                    :index="itemKey(child)"
                    :route="
                      child.query ? { name: child.name, query: child.query } : { name: child.name }
                    "
                    :disabled="child.disabled"
                  >
                    <span class="nav-icon">
                      <SidebarIcon :icon="child.meta?.icon" />
                      <span
                        v-if="child.statusDot"
                        class="nav-status-dot"
                        :class="`is-${child.statusDot}`"
                      ></span>
                    </span>
                    <template #title>
                      <span>{{ t(child.displayName) }}</span>
                    </template>
                  </el-menu-item>
                </template>
              </div>
            </el-collapse-transition>
          </div>
        </template>
      </el-sub-menu>
    </template>
  </el-menu>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { INavigationRoute } from "../NavigationRoutes";
import SidebarIcon from "./SidebarIcon.vue";
import { useRoute, useRouter } from "vue-router";
import { useI18n } from "vue-i18n";

const { t } = useI18n();
const route = useRoute();
const router = useRouter();

function handleParentClick(routeItem: INavigationRoute) {
  // A sub-menu parent with its own destination (marked via `query`) navigates to
  // it on click, in addition to toggling the fly-out — Element's sub-menu title
  // does not navigate on its own in router mode. For Settings this opens the
  // connections overview, for the nested All connections entry likewise.
  if (!routeItem.query) return;
  router.push({ name: routeItem.name, query: routeItem.query }).catch(() => {
    // ignore redundant navigation (already on this route)
  });
}

const props = withDefaults(
  defineProps<{
    items?: INavigationRoute[];
    isCollapse?: boolean;
  }>(),
  {
    items: () => [],
    isCollapse: false,
  },
);

// el-menu index of an entry; parents that share a route name carry their own `index`.
const itemKey = (item: INavigationRoute) => item.index ?? item.name;

// Every entry below the rail, nested levels included (one extra level is supported).
const descendants = (items: INavigationRoute[]): INavigationRoute[] =>
  items.flatMap((item) => (item.children ? [...item.children, ...descendants(item.children)] : []));

// A page nested under the catalog (dashboards) counts as the catalog route on the tab
// its route meta pins.
const nestedCatalogTab = computed(() => route.meta.catalogTab as string | undefined);
const currentName = computed(() => (nestedCatalogTab.value ? "catalog" : (route.name as string)));

const activeIndex = computed(() => {
  const name = currentName.value;
  const tab = nestedCatalogTab.value ?? (route.query.tab as string | undefined);
  const children = descendants(props.items);
  // Sub-items share a route name but differ by ?tab=, so try the composite index
  // first, then the bare name (a child without a tab, or a flattened parent).
  const candidates = tab ? [`${name}:${tab}`, name] : [name];
  for (const candidate of candidates) {
    if (children.some((child) => itemKey(child) === candidate)) return candidate;
  }
  // Unknown tab (e.g. legacy catalog ?tab=dashboards): highlight the first entry on
  // this route so its parent still lights up.
  const first = children.find((child) => child.name === name);
  return first ? itemKey(first) : name;
});

const COLLAPSED_GROUPS_KEY = "flowfile-sidebar-collapsed-groups";

function readCollapsedGroups(): Set<string> {
  try {
    const raw = localStorage.getItem(COLLAPSED_GROUPS_KEY);
    return new Set(raw ? (JSON.parse(raw) as string[]) : []);
  } catch {
    return new Set();
  }
}

// Must precede the immediate activeIndex watcher below, which reads it during setup.
const collapsedGroups = ref<Set<string>>(readCollapsedGroups());

function setCollapsedGroups(next: Set<string>) {
  collapsedGroups.value = next;
  try {
    localStorage.setItem(COLLAPSED_GROUPS_KEY, JSON.stringify([...next]));
  } catch {
    // private mode / blocked storage: state just won't persist
  }
}

// Navigating to an entry inside a collapsed group re-opens that group so the
// active item is never invisibly selected — including a leaf of a nested
// sub-menu whose container carries the group. Immediate, so a deep link into a
// collapsed group is uncovered on first mount too.
watch(
  activeIndex,
  (idx) => {
    for (const item of props.items) {
      for (const child of item.children ?? []) {
        if (!child.group) continue;
        const holdsActive =
          itemKey(child) === idx || descendants([child]).some((d) => itemKey(d) === idx);
        if (holdsActive) {
          const id = `${itemKey(item)}:${child.group.key}`;
          if (collapsedGroups.value.has(id)) {
            const next = new Set(collapsedGroups.value);
            next.delete(id);
            setCollapsedGroups(next);
          }
        }
      }
    }
  },
  { immediate: true },
);

const accordionValue = ref<boolean[]>([]);
onMounted(() => {
  accordionValue.value = props.items.map((item) => isItemExpanded(item));
});

interface ChildSection {
  key: string | null;
  labelKey: string | null;
  children: INavigationRoute[];
}

/** Adjacent children sharing a group key become one collapsible section. */
function childSections(routeItem: INavigationRoute): ChildSection[] {
  const sections: ChildSection[] = [];
  for (const child of routeItem.children ?? []) {
    const key = child.group?.key ?? null;
    const last = sections[sections.length - 1];
    if (last && last.key === key) last.children.push(child);
    else sections.push({ key, labelKey: child.group?.labelKey ?? null, children: [child] });
  }
  return sections;
}

function isGroupCollapsed(parent: string, key: string | null): boolean {
  return key !== null && collapsedGroups.value.has(`${parent}:${key}`);
}

function toggleGroup(parent: string, key: string | null) {
  if (key === null) return;
  const id = `${parent}:${key}`;
  const next = new Set(collapsedGroups.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  setCollapsedGroups(next);
}

function isRouteActive(item: INavigationRoute) {
  return item.name === currentName.value;
}

function isItemExpanded(item: INavigationRoute): boolean {
  if (!item.children) {
    return false;
  }

  const isCurrentItemActive = isRouteActive(item);
  const isChildActive = !!item.children.find((child) =>
    child.children ? isItemExpanded(child) : isRouteActive(child),
  );

  return isCurrentItemActive || isChildActive;
}
</script>

<style scoped>
.el-menu-item [class^="fa-"],
.el-sub-menu [class^="fa-"] {
  margin-right: 8px;
  width: 22px;
  text-align: center;
  font-size: 16px;
  vertical-align: middle;
}

/* Icon wrapper so a status dot can anchor to the icon corner in both the
   expanded and collapsed (rail) layouts. */
.nav-icon {
  position: relative;
  display: inline-flex;
  align-items: center;
  margin-right: 8px;
}

.nav-icon [class^="fa-"] {
  margin-right: 0;
}

/* The dot is an <i> inside the sub-menu title (spans are hidden there); undo the icon sizing. */
.nav-icon i.nav-status-dot {
  width: 8px;
  margin: 0;
  font-size: 0;
}

.el-menu--collapse .nav-icon {
  margin-right: 0;
}

.nav-status-dot {
  position: absolute;
  top: -1px;
  right: -1px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  /* ring in the sidebar color so the dot stays crisp over the glyph */
  box-shadow: 0 0 0 1.5px var(--color-background-primary);
}

.nav-status-dot.is-clean {
  background: var(--color-success, #16a34a);
}

.nav-status-dot.is-unsaved {
  background: var(--color-warning, #d97706);
}

.nav-status-dot.is-external {
  background: var(--color-danger, #ef4444);
}

/* Expand/collapse affordance on the collapsed rail icon */
:deep(.el-sub-menu__title) {
  position: relative;
}

.menu-group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  /* The inline list starts 8px in, so 38px lands the label on the second-level
     icon column (x=46) — inside the parent entry, to the right of the parent's
     own text (x=50 is one step further), instead of hanging out to its left. */
  padding: 10px 10px 4px 38px;
  border: none;
  background: transparent;
  /* A section label reads as a parent only when it is not smaller than the rows
     under it; 11px uppercase was sitting below the 14px items. */
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--color-text-tertiary);
  cursor: pointer;
  user-select: none;
}

.menu-group-header:hover {
  color: var(--color-text-secondary);
}

/* Beats the generic sub-menu fa- sizing rule above (element + two classes). */
.menu-group-header i.menu-group-chevron {
  width: auto;
  margin-right: 0;
  font-size: 9px;
  transition: transform var(--transition-fast, 0.15s ease);
}

/* The group header sits inside an el-sub-menu, so the expanded-layout icon rule
   below (`.el-sub-menu [class^="fa-"]`, 18px) wins over the 9px above unless it
   is re-stated at the same depth. One chevron size everywhere keeps the
   expand/collapse affordances consistent. */
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .menu-group-header i.menu-group-chevron,
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .submenu-caret {
  width: auto;
  margin-right: 0;
  font-size: 11px;
  color: var(--color-text-tertiary);
}

.menu-group-chevron.is-collapsed {
  transform: rotate(-90deg);
}

.submenu-caret {
  position: absolute;
  right: 5px;
  top: 50%;
  width: auto;
  transform: translateY(-50%);
  font-size: 9px;
  color: var(--color-text-tertiary);
  cursor: pointer;
}
</style>

<!-- Global: the fly-out popover is teleported to <body>, so scoped styles can't
     reach it. Gives the collapsed sub-menu fly-out a clear header and keeps the
     item list compact — the default Element item height (56px) makes a 7-item
     menu very tall. Shared by the Connections and Catalog sub-menus. -->
<style>
.sidebar-submenu-popper {
  --el-menu-item-height: 38px;
  --el-menu-sub-item-height: 38px;
}

.sidebar-submenu-popper .el-menu--popup {
  min-width: 184px;
  padding: var(--spacing-2);
}

.sidebar-submenu-popper .el-menu-item {
  height: 38px;
  line-height: 38px;
  padding: 0 var(--spacing-4);
  border-radius: var(--border-radius-md);
}

/* Smaller, lighter icons with real breathing room between icon and label —
   the teleported popper doesn't inherit MenuAccordion's scoped icon rule. */
.sidebar-submenu-popper .el-menu-item .nav-icon {
  position: relative;
  display: inline-flex;
  align-items: center;
  margin-right: 12px;
}

.sidebar-submenu-popper .el-menu-item [class^="fa-"] {
  width: 18px;
  font-size: 14px;
  text-align: center;
  vertical-align: middle;
}

.sidebar-submenu-popper .nav-status-dot {
  position: absolute;
  top: -1px;
  right: -1px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  box-shadow: 0 0 0 1.5px var(--color-background-primary);
}

.sidebar-submenu-popper .nav-status-dot.is-clean {
  background: var(--color-success, #16a34a);
}

.sidebar-submenu-popper .nav-status-dot.is-unsaved {
  background: var(--color-warning, #d97706);
}

.sidebar-submenu-popper .nav-status-dot.is-external {
  background: var(--color-danger, #ef4444);
}

/* ===== 侧栏菜单：展开 / 收起 =====
   `el-sub-menu__title` 是 Element 的内部元素，scoped 的 [data-v] 属性落不到它身上，
   所以在全局块里用 `.sidebar` 前缀限定作用域，展开态与收起态才能保持同一套尺寸。 */
.sidebar .el-menu-vertical-demo {
  background: transparent;
  border-right: none;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 8px;
  /* Element indents with base + level × level-padding (20/40/60 by default).
     An 18px step puts the label columns at 50 / 68 / 86 — an even ladder that
     matches the 14/13/12.5px type scale and reads as three distinct levels. */
  --el-menu-base-level-padding: 20px;
  --el-menu-level-padding: 18px;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu-item,
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-sub-menu__title {
  height: 40px;
  line-height: 1;
  padding: 0 10px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-secondary);
  transition:
    background-color 0.15s ease,
    color 0.15s ease;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu-item:hover,
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-sub-menu__title:hover {
  background-color: var(--color-background-tertiary);
  color: var(--color-text-primary);
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu-item.is-active,
.sidebar
  .el-menu-vertical-demo:not(.el-menu--collapse)
  .el-sub-menu.is-active
  > .el-sub-menu__title {
  background-color: var(--sidebar-active-bg);
  color: var(--sidebar-active-fg);
  font-weight: 600;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .nav-icon {
  /* 22px keeps the L1 label column in step with the nested rows: at 28px the
     wider slot ate the 20px indent L2 gets, so L1 and L2 text sat 6px apart. */
  width: 22px;
  flex-shrink: 0;
  margin-right: 0;
  justify-content: center;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu-item [class^="fa-"],
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-sub-menu [class^="fa-"] {
  width: auto;
  margin-right: 0;
  font-size: 18px;
  color: inherit;
}

/* Depth ladder. Every level used to render at the L1 size (14px text, 18px icon,
   40px row), so a nested entry looked identical to a top-level one and only the
   inline padding said otherwise. Each step down now shrinks a little. */
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .el-menu-item,
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .el-sub-menu__title {
  height: 34px;
  font-size: 13px;
  font-weight: 450;
  color: var(--color-text-secondary);
}

.sidebar
  .el-menu-vertical-demo:not(.el-menu--collapse)
  .el-menu--inline
  .el-menu-item
  [class^="fa-"],
.sidebar
  .el-menu-vertical-demo:not(.el-menu--collapse)
  .el-menu--inline
  .el-sub-menu__title
  [class^="fa-"] {
  font-size: 15px;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .nav-icon {
  width: 22px;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .sidebar-icon {
  width: 15px;
  height: 15px;
  font-size: 15px;
}

/* Third level: the leaves of a nested sub-menu. */
.sidebar
  .el-menu-vertical-demo:not(.el-menu--collapse)
  .el-menu--inline
  .el-menu--inline
  .el-menu-item {
  height: 32px;
  font-size: 12.5px;
  color: var(--color-text-tertiary);
}

.sidebar
  .el-menu-vertical-demo:not(.el-menu--collapse)
  .el-menu--inline
  .el-menu--inline
  .el-menu-item
  [class^="fa-"] {
  font-size: 14px;
}

.sidebar
  .el-menu-vertical-demo:not(.el-menu--collapse)
  .el-menu--inline
  .el-menu--inline
  .el-menu-item
  .sidebar-icon {
  width: 14px;
  height: 14px;
  font-size: 14px;
}

/* The inline sub-menu's own caret matches the group chevron instead of Element's
   default 12px/18px mix. */
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .el-sub-menu__icon-arrow {
  font-size: 11px;
  right: 10px;
}

/* --- Reading rhythm ---------------------------------------------------------
   Groups used to butt straight onto the row above them and nested rows touched
   each other, so five sections read as one 30-row wall. A group now opens with
   air, and every nested row keeps a 1px breathing gap. */
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .menu-group-header {
  padding-top: 14px;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .el-menu-item,
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu--inline .el-sub-menu__title {
  margin: 1px 0;
}

/* A hairline rail behind a group's entries ties them to the section label without
   another colour or box. */
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .menu-group {
  position: relative;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .menu-group::before {
  content: "";
  position: absolute;
  left: 36px;
  top: 26px;
  bottom: 6px;
  width: 1px;
  background: var(--color-border-primary);
  opacity: 0.55;
  pointer-events: none;
}

/* Long labels (a nested "Google Analytics") truncate instead of pushing the
   row's padding out of line. */
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu-item,
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-sub-menu__title {
  overflow: hidden;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-menu-item > span:not(.nav-icon),
.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .el-sub-menu__title > span:not(.nav-icon) {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Element 线性图标：颜色跟随所在行，悬停/选中自动生效 */
.sidebar .el-menu-vertical-demo .sidebar-icon {
  color: inherit;
}

/* 手写描边图标：笔画更细，同一尺寸下视觉比实心图标小，所以给到 20px */
.sidebar .sidebar-stroke-icon {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  color: inherit;
}

.sidebar .el-menu-vertical-demo:not(.el-menu--collapse) .sidebar-icon {
  width: 18px;
  height: 18px;
  font-size: 18px;
}

/* 收起态：图标栏，所有行同宽同高、图标统一水平居中；
   带子菜单的行不再渲染右侧小箭头（它会挤偏图标），点击整行照旧打开浮层。 */
.sidebar .el-menu-vertical-demo.el-menu--collapse {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 4px;
  padding: 10px 8px;
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .el-menu-item,
.sidebar .el-menu-vertical-demo.el-menu--collapse .el-sub-menu__title {
  width: 100%;
  height: 40px;
  margin: 0;
  padding: 0;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  overflow: hidden;
  transition:
    background-color 0.15s ease,
    color 0.15s ease;
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .el-menu-item:hover,
.sidebar .el-menu-vertical-demo.el-menu--collapse .el-sub-menu__title:hover {
  background-color: var(--color-background-tertiary);
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .el-menu-item.is-active,
.sidebar .el-menu-vertical-demo.el-menu--collapse .el-sub-menu.is-active > .el-sub-menu__title {
  background-color: var(--sidebar-active-bg);
  color: var(--sidebar-active-fg);
}

/* 图标容器固定占满行宽并居中，抹平普通项与子菜单项的差异 */
.sidebar .el-menu-vertical-demo.el-menu--collapse .nav-icon {
  position: relative;
  width: 100%;
  height: 100%;
  margin: 0;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .submenu-caret {
  display: none;
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .el-menu-item [class^="fa-"],
.sidebar .el-menu-vertical-demo.el-menu--collapse .el-sub-menu [class^="fa-"] {
  width: 18px;
  height: 18px;
  margin: 0;
  font-size: 18px;
  line-height: 18px;
  text-align: center;
  color: var(--color-text-secondary);
  transition: color 0.15s ease;
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .sidebar-icon {
  width: 18px;
  height: 18px;
  font-size: 18px;
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .el-menu-item:hover [class^="fa-"],
.sidebar .el-menu-vertical-demo.el-menu--collapse .el-sub-menu__title:hover [class^="fa-"] {
  color: var(--color-text-primary);
}

.sidebar .el-menu-vertical-demo.el-menu--collapse .el-menu-item.is-active [class^="fa-"],
.sidebar
  .el-menu-vertical-demo.el-menu--collapse
  .el-sub-menu.is-active
  > .el-sub-menu__title
  [class^="fa-"] {
  color: var(--sidebar-active-fg);
}

.sidebar-submenu-popper .el-sub-menu__title {
  height: 38px;
  line-height: 38px;
  padding: 0 var(--spacing-4);
  border-radius: var(--border-radius-md);
}

.sidebar-submenu-popper .el-sub-menu__title .nav-icon {
  position: relative;
  display: inline-flex;
  align-items: center;
  margin-right: 12px;
}

.sidebar-submenu-popper .el-sub-menu__title [class^="fa-"] {
  width: 18px;
  font-size: 14px;
  text-align: center;
  vertical-align: middle;
}

.sidebar-submenu-popper .el-menu-item-group__title {
  padding: var(--spacing-2) var(--spacing-4) var(--spacing-1);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--color-text-tertiary);
}
</style>
