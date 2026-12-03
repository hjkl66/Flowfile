import {
  Bell,
  Box,
  Calendar,
  ChatDotRound,
  Clock,
  Coin,
  Connection,
  Document,
  Files,
  FolderOpened,
  Grid,
  House,
  InfoFilled,
  Link,
  Lock,
  PieChart,
  Promotion,
  QuestionFilled,
  Reading,
  Search,
  SetUp,
  Setting,
  Share,
  Shop,
  Star,
  Tools,
  User,
} from "@element-plus/icons-vue";
import type { Component } from "vue";

/**
 * 侧栏图标：用 Element Plus 的线性图标替换 FontAwesome 的实心图标，
 * 描边更细、视觉重量更轻，和框架里其他 Element 组件也更统一。
 *
 * 键沿用 NavigationRoutes / catalogTabs 里已有的 FontAwesome class，
 * 这样路由定义不用改；未收录的 class 由 SidebarIcon 回退到 FontAwesome。
 */
const ICONS: Record<string, Component> = {
  "fa-solid fa-house": House,
  "fa-solid fa-diagram-project": Share,
  "fa-solid fa-folder-tree": Files,
  "fa-solid fa-folder-open": FolderOpened,
  "fa-solid fa-gear": Setting,
  "fa-solid fa-link": Link,
  "fa-solid fa-grip": Grid,
  "fa-solid fa-puzzle-piece": SetUp,
  "fa-solid fa-code-branch": Connection,
  "fa-solid fa-user-group": User,
  "fa-solid fa-users-cog": Tools,
  "fa-solid fa-star": Star,
  "fa-solid fa-code": Document,
  "fa-solid fa-book": Reading,
  "fa-solid fa-chart-pie": PieChart,
  "fa-solid fa-clock-rotate-left": Clock,
  "fa-solid fa-calendar-days": Calendar,
  "fa-solid fa-bell": Bell,
  "fa-solid fa-plug": Connection,
  "fa-solid fa-cube": Box,
  "fa-solid fa-store": Shop,
  "fa-solid fa-database": Coin,
  "fa-solid fa-network-wired": Share,
  "fa-solid fa-shield-halved": Lock,
  "fa-solid fa-tower-broadcast": Promotion,
  "fa-solid fa-magnifying-glass": Search,
  "fa-solid fa-circle-info": InfoFilled,
  "fa-solid fa-comment-dots": ChatDotRound,
  "fa-solid fa-circle-question": QuestionFilled,
};

export const sidebarIcon = (faClass?: string): Component | undefined =>
  faClass ? ICONS[faClass] : undefined;
