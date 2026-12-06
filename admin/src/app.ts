import "./styles/admin.css";
import { adminApi } from "./api/adminApi";
import { renderGameConfigScreen } from "./screens/GameConfigScreen";
import { renderMapAreasScreen } from "./screens/MapAreasScreen";
import {
  renderAnalyticsScreen,
  renderAuditLogsScreen,
  renderHealthScreen,
  renderNotificationsScreen,
  renderOperatorsScreen,
  renderRoomsScreen,
  renderSecurityScreen,
  renderSettingsScreen,
  renderUsersScreen,
} from "./screens/OperationsScreens";
import { renderLiveGamesScreen, renderOverviewScreen } from "./screens/OverviewAndGames";
import { esc, icon, type AdminIconName } from "./utils/icons";

type SectionId =
  | "overview"
  | "live-games"
  | "areas"
  | "modes"
  | "rules"
  | "users"
  | "rooms"
  | "notifications"
  | "analytics"
  | "security"
  | "health"
  | "operators"
  | "settings"
  | "audit";

const NAV_ITEMS: Array<{ id: SectionId; label: string; ic: AdminIconName }> = [
  { id: "overview", label: "Genel Bakis", ic: "dashboard" },
  { id: "live-games", label: "Canli Oyunlar", ic: "gamepad" },
  { id: "areas", label: "Harita ve Alanlar", ic: "map" },
  { id: "modes", label: "Oyun Modlari", ic: "layers" },
  { id: "rules", label: "Oyun Kurallari", ic: "sliders" },
  { id: "users", label: "Oyuncular", ic: "users" },
  { id: "rooms", label: "Odalar ve Davetler", ic: "door" },
  { id: "notifications", label: "Bildirimler", ic: "bell" },
  { id: "analytics", label: "Analitik ve Raporlar", ic: "analytics" },
  { id: "security", label: "Guvenlik ve Moderasyon", ic: "shield" },
  { id: "health", label: "Sistem Sagligi", ic: "health" },
  { id: "operators", label: "Yonetici ve Yetkiler", ic: "adminUsers" },
  { id: "settings", label: "Genel Ayarlar", ic: "settings" },
  { id: "audit", label: "Denetim Kayitlari", ic: "file" },
];

const root = document.getElementById("admin-app") as HTMLElement;
let activeSection: SectionId = "overview";
let adminUser: any = null;
let tileUrl = "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png";
let tileAttr = "OpenStreetMap contributors, CARTO";
let mobileDrawerOpen = false;
let sectionCleanup: (() => void) | null = null;

function renderLogin(errorText = ""): void {
  root.innerHTML = `
    <div style="min-height:100dvh;display:flex;align-items:center;justify-content:center;padding:20px;">
      <div class="card" style="width:100%;max-width:400px;display:flex;flex-direction:column;gap:14px;">
        <div style="display:flex;align-items:center;gap:10px;color:var(--accent-primary);">
          ${icon("shield", 26)}
          <div>
            <h1 style="margin:0;font-size:19px;">Zipe Game Yonetim Paneli</h1>
            <div style="font-size:12px;color:var(--text-secondary);">RBAC Yetkili Operasyon Girisi</div>
          </div>
        </div>
        ${errorText ? `<div class="card" style="border-color:var(--accent-danger);color:#FCA5A5;">${esc(errorText)}</div>` : ""}
        <form id="admin-login-form" style="display:flex;flex-direction:column;gap:12px;">
          <div>
            <label class="label">Yonetici Kullanici Adi</label>
            <input class="input" id="adm-user" value="superadmin" required />
          </div>
          <div>
            <label class="label">Parola</label>
            <input class="input" id="adm-pass" type="password" required />
          </div>
          <button class="btn btn-primary" type="submit">${icon("lock", 15)} Giris Yap</button>
        </form>
      </div>
    </div>
  `;

  root.querySelector("#admin-login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const u = (root.querySelector("#adm-user") as HTMLInputElement).value.trim();
    const p = (root.querySelector("#adm-pass") as HTMLInputElement).value;
    try {
      const res = await adminApi.login(u, p);
      adminApi.setToken(res.access_token);
      await loadSession();
    } catch (err) {
      renderLogin(err instanceof Error ? err.message : "Giris basarisiz");
    }
  });
}

async function loadSession(): Promise<void> {
  if (!adminApi.getToken()) {
    renderLogin();
    return;
  }
  try {
    const me = await adminApi.getMe();
    adminUser = me.user;
    if (me.client_config?.map_tile_url) tileUrl = me.client_config.map_tile_url;
    if (me.client_config?.map_tile_attribution) tileAttr = me.client_config.map_tile_attribution;
    renderShell();
  } catch {
    adminApi.setToken(null);
    renderLogin("Oturum suresi doldu.");
  }
}

function renderShell(): void {
  root.innerHTML = `
    <div class="admin-shell">
      <aside class="sidebar ${mobileDrawerOpen ? "open" : ""}" id="adm-sidebar">
        <div class="sidebar-brand">
          ${icon("compass", 22)}
          <div>
            <div style="font-weight:700;font-size:15px;">Zipe Admin</div>
            <div style="font-size:11px;color:var(--text-secondary);">Operasyon Merkezi</div>
          </div>
        </div>
        ${NAV_ITEMS.map(
          (item) => `
          <button class="nav-btn ${activeSection === item.id ? "active" : ""}" data-nav="${item.id}">
            ${icon(item.ic, 16)}
            <span>${item.label}</span>
          </button>
        `
        ).join("")}
      </aside>

      <div class="main-col">
        <header class="topbar">
          <div style="display:flex;align-items:center;gap:10px;">
            <button class="btn btn-ghost btn-sm mobile-menu-btn" id="adm-menu-btn">${icon("menu", 16)}</button>
            <strong style="font-size:14px;">${NAV_ITEMS.find((i) => i.id === activeSection)?.label || ""}</strong>
          </div>
          <div style="display:flex;align-items:center;gap:10px;">
            <span class="pill pill-ok">${esc(adminUser?.system_role)}</span>
            <span style="font-size:13px;font-weight:600;">${esc(adminUser?.display_name)}</span>
            <button class="btn btn-ghost btn-sm" id="adm-logout" title="Cikis">${icon("logout", 15)}</button>
          </div>
        </header>

        <main class="workspace" id="adm-workspace"></main>
      </div>

      <nav class="mobile-bottom-nav">
        ${(["overview", "live-games", "areas", "rules", "users"] as SectionId[])
          .map((sid) => {
            const it = NAV_ITEMS.find((i) => i.id === sid)!;
            return `
              <button class="btn btn-ghost btn-sm" data-nav="${it.id}" style="border:none;flex-direction:column;gap:2px;font-size:10px;color:${
                activeSection === it.id ? "var(--accent-primary)" : "var(--text-secondary)"
              };">
                ${icon(it.ic, 16)}
                <span>${it.label.split(" ")[0]}</span>
              </button>
            `;
          })
          .join("")}
      </nav>
    </div>
  `;

  root.querySelector("#adm-menu-btn")?.addEventListener("click", () => {
    mobileDrawerOpen = !mobileDrawerOpen;
    root.querySelector("#adm-sidebar")?.classList.toggle("open", mobileDrawerOpen);
  });

  root.querySelector("#adm-logout")?.addEventListener("click", () => {
    adminApi.setToken(null);
    adminUser = null;
    renderLogin();
  });

  root.querySelectorAll<HTMLButtonElement>("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeSection = btn.dataset.nav as SectionId;
      mobileDrawerOpen = false;
      renderShell();
    });
  });

  void renderActiveSection();
}

async function renderActiveSection(): Promise<void> {
  sectionCleanup?.();
  sectionCleanup = null;
  const ws = document.getElementById("adm-workspace") as HTMLElement;
  if (!ws) return;

  try {
    if (activeSection === "overview") await renderOverviewScreen(ws);
    else if (activeSection === "live-games") sectionCleanup = await renderLiveGamesScreen(ws, tileUrl, tileAttr);
    else if (activeSection === "areas") sectionCleanup = await renderMapAreasScreen(ws, tileUrl, tileAttr);
    else if (activeSection === "modes") await renderGameConfigScreen(ws, true);
    else if (activeSection === "rules") await renderGameConfigScreen(ws, false);
    else if (activeSection === "users") await renderUsersScreen(ws);
    else if (activeSection === "rooms") await renderRoomsScreen(ws);
    else if (activeSection === "notifications") await renderNotificationsScreen(ws);
    else if (activeSection === "analytics") await renderAnalyticsScreen(ws);
    else if (activeSection === "security") await renderSecurityScreen(ws);
    else if (activeSection === "health") await renderHealthScreen(ws);
    else if (activeSection === "operators") await renderOperatorsScreen(ws);
    else if (activeSection === "settings") await renderSettingsScreen(ws);
    else if (activeSection === "audit") await renderAuditLogsScreen(ws);
  } catch (err) {
    ws.innerHTML = `<div class="card" style="border-color:var(--accent-danger);color:#FCA5A5;">${esc(err instanceof Error ? err.message : "Yukleme hatasi")}</div>`;
  }
}

void loadSession();
