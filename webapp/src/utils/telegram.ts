interface TelegramWebApp {
  initData: string;
  initDataUnsafe?: {
    start_param?: string;
  };
  ready: () => void;
  expand: () => void;
  setHeaderColor?: (color: string) => void;
  setBackgroundColor?: (color: string) => void;
  HapticFeedback?: {
    impactOccurred: (style: "light" | "medium" | "heavy" | "rigid" | "soft") => void;
    notificationOccurred: (type: "error" | "success" | "warning") => void;
    selectionChanged: () => void;
  };
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebApp;
    };
  }
}

export function initTelegramWebApp(): TelegramWebApp | null {
  const wa = window.Telegram?.WebApp;
  if (!wa) return null;
  try {
    wa.ready();
    wa.expand();
    wa.setHeaderColor?.("#080B10");
    wa.setBackgroundColor?.("#080B10");
  } catch {
    // Ignore outside Telegram client
  }
  return wa;
}

export function getTelegramInitData(): string {
  return window.Telegram?.WebApp?.initData || "";
}

export function triggerHaptic(type: "impact" | "success" | "warning" | "error" | "select"): void {
  const hf = window.Telegram?.WebApp?.HapticFeedback;
  if (!hf) return;
  try {
    if (type === "impact") hf.impactOccurred("medium");
    else if (type === "select") hf.selectionChanged();
    else hf.notificationOccurred(type);
  } catch {
    // Ignore unsupported platform
  }
}

export function parseDeepLinkParams(): { roomCode: string | null; inviteToken: string | null } {
  const params = new URLSearchParams(window.location.search);
  const room = params.get("room");
  const invite = params.get("invite");
  const startParam = window.Telegram?.WebApp?.initDataUnsafe?.start_param;
  if (!room && startParam) {
    return { roomCode: startParam.toUpperCase(), inviteToken: invite };
  }
  return {
    roomCode: room ? room.toUpperCase() : null,
    inviteToken: invite,
  };
}
