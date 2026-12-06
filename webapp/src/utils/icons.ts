import {
  AlertTriangle,
  ArrowLeft,
  Bell,
  Check,
  CheckCircle2,
  Compass,
  Copy,
  Crosshair,
  Eye,
  Flag,
  HelpCircle,
  Home,
  Lock,
  LogOut,
  MapPin,
  MessageSquare,
  Navigation,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Send,
  Settings,
  Shield,
  ShieldAlert,
  Square,
  Target,
  Users,
  Volume2,
  VolumeX,
  Wifi,
  WifiOff,
  X,
  createElement,
} from "lucide";

const ICON_MAP = {
  alert: AlertTriangle,
  back: ArrowLeft,
  bell: Bell,
  check: Check,
  checkCircle: CheckCircle2,
  compass: Compass,
  copy: Copy,
  crosshair: Crosshair,
  eye: Eye,
  flag: Flag,
  help: HelpCircle,
  home: Home,
  lock: Lock,
  logout: LogOut,
  mapPin: MapPin,
  message: MessageSquare,
  navigation: Navigation,
  pause: Pause,
  play: Play,
  plus: Plus,
  radio: Radio,
  refresh: RefreshCw,
  send: Send,
  settings: Settings,
  shield: Shield,
  shieldAlert: ShieldAlert,
  square: Square,
  target: Target,
  users: Users,
  volumeOn: Volume2,
  volumeOff: VolumeX,
  wifi: Wifi,
  wifiOff: WifiOff,
  close: X,
} as const;

export type IconName = keyof typeof ICON_MAP;

export function svgIcon(name: IconName, size = 18, className = ""): string {
  const iconNode = ICON_MAP[name];
  const el = createElement(iconNode);
  el.setAttribute("width", String(size));
  el.setAttribute("height", String(size));
  el.setAttribute("stroke-width", "2");
  el.setAttribute("class", `z-icon ${className}`.trim());
  el.setAttribute("aria-hidden", "true");
  return el.outerHTML;
}
