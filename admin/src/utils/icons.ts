import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Check,
  Compass,
  DoorOpen,
  Download,
  Eye,
  FileText,
  Gamepad2,
  HeartPulse,
  History,
  LayoutDashboard,
  Layers,
  Lock,
  LogOut,
  Map,
  Menu,
  Pause,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  Settings,
  Shield,
  Sliders,
  Square,
  Trash2,
  UserCheck,
  Users,
  X,
  createElement,
} from "lucide";

const ICONS = {
  activity: Activity,
  alert: AlertTriangle,
  analytics: BarChart3,
  bell: Bell,
  check: Check,
  compass: Compass,
  door: DoorOpen,
  download: Download,
  eye: Eye,
  file: FileText,
  gamepad: Gamepad2,
  health: HeartPulse,
  history: History,
  dashboard: LayoutDashboard,
  layers: Layers,
  lock: Lock,
  logout: LogOut,
  map: Map,
  menu: Menu,
  pause: Pause,
  play: Play,
  plus: Plus,
  refresh: RefreshCw,
  reset: RotateCcw,
  save: Save,
  search: Search,
  settings: Settings,
  shield: Shield,
  sliders: Sliders,
  square: Square,
  trash: Trash2,
  adminUsers: UserCheck,
  users: Users,
  close: X,
} as const;

export type AdminIconName = keyof typeof ICONS;

export function icon(name: AdminIconName, size = 16): string {
  const el = createElement(ICONS[name]);
  el.setAttribute("width", String(size));
  el.setAttribute("height", String(size));
  el.setAttribute("stroke-width", "2");
  el.setAttribute("class", "z-icon");
  el.setAttribute("aria-hidden", "true");
  return el.outerHTML;
}

export function esc(val: unknown): string {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
