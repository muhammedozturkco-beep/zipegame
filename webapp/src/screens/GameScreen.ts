import { api } from "../api/client";
import { mountBottomSheet, type SheetTab } from "../components/BottomSheet";
import { tr } from "../i18n/tr";
import { GameMapController } from "../map/GameMap";
import { escapeHtml } from "../map/markers";
import type { GpsAndWakeLockManager } from "../realtime/gps";
import type { RealtimeClient } from "../realtime/ws";
import { store } from "../state/store";
import type { RoomPlayerView } from "../types/models";
import { svgIcon } from "../utils/icons";
import { isSoundMuted, setSoundMuted } from "../utils/sound";

export interface GameScreenActions {
  ws: RealtimeClient;
  gps: GpsAndWakeLockManager;
  onExitToResults: () => void;
  onLeaveRoom: () => void;
}

export function renderGameScreen(container: HTMLElement, actions: GameScreenActions): () => void {
  const initialState = store.get();
  if (!initialState.snapshot || !initialState.user) return () => {};

  let mapCtrl: GameMapController | null = null;
  let sheetCleanup: (() => void) | null = null;
  let sheetOpen = false;
  let sheetTab: SheetTab = "ALL";
  let showPingModal = false;
  let showCatchModal = false;
  let showMockPanel = false;
  let selectedPlayerCard: RoomPlayerView | null = null;
  let routePlaybackTimer: number | null = null;

  container.innerHTML = `
    <div class="map-screen">
      <div id="live-map-canvas" class="map-canvas"></div>

      <div class="top-hud">
        <div class="hud-bar">
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="pill pill-info" id="hud-phase-pill">...</span>
            <span class="hud-timer" id="hud-timer">--:--</span>
          </div>
          <div style="display:flex;align-items:center;gap:6px;">
            <button class="btn btn-ghost btn-sm" id="hud-center-btn" style="min-height:34px;padding:4px 8px;" title="Konumuma Odaklan">
              ${svgIcon("crosshair", 15)}
            </button>
            <button class="btn btn-ghost btn-sm" id="hud-mute-btn" style="min-height:34px;padding:4px 8px;" title="Ses">
              ${svgIcon(isSoundMuted() ? "volumeOff" : "volumeOn", 15)}
            </button>
            <button class="btn btn-ghost btn-sm" id="hud-leave-btn" style="min-height:34px;padding:4px 8px;" title="${tr.leave}">
              ${svgIcon("logout", 15)}
            </button>
          </div>
        </div>

        <div class="hud-subbar" id="hud-status-pills"></div>
        <div id="hud-banner-slot"></div>
      </div>

      <div id="mock-gps-slot" style="position:absolute;right:10px;bottom:145px;z-index:420;"></div>

      <div class="bottom-dock" id="bottom-dock"></div>
      <div id="sheet-host"></div>
      <div id="modal-host"></div>
    </div>
  `;

  const mapEl = container.querySelector("#live-map-canvas") as HTMLElement;
  mapCtrl = new GameMapController(
    mapEl,
    initialState.clientConfig.map_tile_url,
    initialState.clientConfig.map_tile_attribution,
    (lat, lng) => {
      if (store.get().clientConfig.debug_mode && store.get().gpsState === "MOCK") {
        actions.gps.setMockPosition(lat, lng);
      }
    }
  );

  function updateHudAndMap(): void {
    const st = store.get();
    const snap = st.snapshot;
    const user = st.user;
    if (!snap || !user || !mapCtrl) return;

    if (["FINISHED", "CANCELLED", "ABORTED"].includes(snap.game.status)) {
      actions.onExitToResults();
      return;
    }

    const selfPlayer = snap.players.find((p) => p.user_id === user.id);
    const phaseEl = container.querySelector("#hud-phase-pill");
    if (phaseEl) {
      phaseEl.textContent = tr.game.phases[snap.game.status] || snap.game.status;
      phaseEl.className = `pill ${snap.game.status === "ACTIVE" ? "pill-seeker" : snap.game.status === "PAUSED" ? "pill-warn" : "pill-info"}`;
    }

    // Status pills (WS, GPS, WakeLock, Remaining Hiders)
    const pillsEl = container.querySelector("#hud-status-pills");
    if (pillsEl) {
      const wsPill =
        st.wsStatus === "CONNECTED"
          ? `<span class="pill pill-hider">${svgIcon("wifi", 12)} ${tr.game.wsConnected}</span>`
          : st.wsStatus === "RECONNECTING" || st.wsStatus === "CONNECTING"
            ? `<span class="pill pill-warn">${svgIcon("refresh", 12)} ${tr.game.wsReconnecting}</span>`
            : `<span class="pill pill-seeker">${svgIcon("wifiOff", 12)} ${tr.game.wsOffline}</span>`;

      const reading = st.lastGpsReading;
      const ageSec = reading ? Math.round((Date.now() - reading.timestamp) / 1000) : 999;
      let gpsPill = `<span class="pill pill-seeker">${svgIcon("mapPin", 12)} ${tr.game.gpsDenied}</span>`;
      if (st.gpsState === "MOCK" && reading) {
        gpsPill = `<span class="pill pill-warn">${svgIcon("crosshair", 12)} Mock GPS (${Math.round(reading.accuracy)} m)</span>`;
      } else if (st.gpsState === "ACTIVE" && reading) {
        const fresh = ageSec <= 15;
        gpsPill = `<span class="pill ${fresh ? "pill-hider" : "pill-warn"}">${svgIcon("mapPin", 12)} ${
          fresh ? `${tr.game.gpsFresh} (${Math.round(reading.accuracy)} m)` : `${tr.game.gpsStale} (${ageSec}s)`
        }</span>`;
      }

      const wakePill = `<span class="pill">${svgIcon(st.wakeLockActive ? "lock" : "alert", 12)} ${
        st.wakeLockActive ? tr.game.wakeLockOn : tr.game.wakeLockOff
      }</span>`;

      const hidersLeft = snap.players.filter((p) => p.role === "HIDER" && p.player_status === "ACTIVE").length;
      const hidersPill = `<span class="pill pill-info">${svgIcon("users", 12)} Kacak: ${hidersLeft}</span>`;

      pillsEl.innerHTML = `${wsPill}${gpsPill}${wakePill}${hidersPill}`;
    }

    // Banner slot
    const bannerEl = container.querySelector("#hud-banner-slot");
    if (bannerEl) {
      if (st.bannerAlert) {
        bannerEl.innerHTML = `
          <div class="capture-banner">
            ${svgIcon("bell", 18)}
            <div>
              <div style="font-size:13px;">${escapeHtml(st.bannerAlert.title)}</div>
              <div style="font-size:11px;font-weight:500;opacity:0.9;">${escapeHtml(st.bannerAlert.subtitle)}</div>
            </div>
          </div>
        `;
      } else if (selfPlayer?.role === "SEEKER" && snap.game.status === "HIDING") {
        bannerEl.innerHTML = `
          <div class="card" style="background:rgba(245,158,11,0.92);color:#111827;padding:8px 12px;font-weight:700;font-size:12px;">
            ${svgIcon("alert", 14)} ${tr.game.hidingSeekerLock}
          </div>
        `;
      } else if (selfPlayer?.role === "SPECTATOR") {
        bannerEl.innerHTML = `
          <div class="card" style="background:rgba(16,22,33,0.92);padding:8px 12px;font-size:12px;color:var(--text-secondary);">
            ${svgIcon("eye", 14)} ${tr.game.spectatorNotice}
          </div>
        `;
      } else {
        bannerEl.innerHTML = "";
      }
    }

    // Map layers
    mapCtrl.renderArea(snap.area);
    mapCtrl.renderSafeZone(snap.game.safe_zone);
    mapCtrl.renderCheckpoints(snap.game.active_checkpoints || []);
    mapCtrl.renderPings(snap.pings || []);
    const staleSec = Number(snap.game.config_snapshot?.location?.location_timeout_seconds ?? 30);
    mapCtrl.renderPlayers(snap.players, snap.locations, user.id, staleSec, (player) => {
      selectedPlayerCard = player;
      renderModals();
    });

    // Bottom Dock
    const dockEl = container.querySelector("#bottom-dock");
    if (dockEl && selfPlayer) {
      const isOwner = snap.room.owner_user_id === user.id;
      const isSeeker = selfPlayer.role === "SEEKER" && selfPlayer.player_status === "ACTIVE";
      const isSpectator = selfPlayer.role === "SPECTATOR";
      const roleClass = isSeeker ? "pill-seeker" : selfPlayer.role === "HIDER" ? "pill-hider" : "";

      dockEl.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <div style="display:flex;align-items:center;gap:6px;">
            <span class="pill ${roleClass}">${tr.game.roles[selfPlayer.role] || selfPlayer.role}</span>
            ${selfPlayer.team !== "NONE" ? `<span class="pill">${escapeHtml(selfPlayer.team)}</span>` : ""}
          </div>
          ${
            isOwner
              ? `<div style="display:flex;gap:6px;">
                   ${
                     snap.game.status === "PAUSED"
                       ? `<button class="btn btn-hider btn-sm" id="owner-resume-btn" style="min-height:32px;padding:4px 10px;">${svgIcon("play", 13)} ${tr.game.resumeBtn}</button>`
                       : `<button class="btn btn-ghost btn-sm" id="owner-pause-btn" style="min-height:32px;padding:4px 10px;">${svgIcon("pause", 13)} ${tr.game.pauseBtn}</button>`
                   }
                   <button class="btn btn-seeker btn-sm" id="owner-finish-btn" style="min-height:32px;padding:4px 10px;">${svgIcon("square", 13)} ${tr.game.finishBtn}</button>
                 </div>`
              : `<span style="font-size:11px;color:var(--text-secondary);font-family:var(--font-mono);">${escapeHtml(snap.room.code)}</span>`
          }
        </div>
        <div class="dock-actions">
          <button class="dock-btn ${isSeeker ? "dock-btn-seeker" : ""}" id="dock-catch-btn" ${!isSeeker || snap.game.status !== "ACTIVE" ? "disabled" : ""}>
            ${svgIcon("target", 18)}
            <span>${tr.game.catchBtn}</span>
          </button>
          <button class="dock-btn dock-btn-primary" id="dock-ping-btn" ${isSpectator ? "disabled" : ""}>
            ${svgIcon("radio", 18)}
            <span>${tr.game.pingBtn}</span>
          </button>
          <button class="dock-btn" id="dock-players-btn">
            ${svgIcon("users", 18)}
            <span>${tr.game.playersBtn}</span>
          </button>
          <button class="dock-btn" id="dock-events-btn">
            ${svgIcon("message", 18)}
            <span>${tr.game.eventsBtn}</span>
          </button>
        </div>
      `;

      dockEl.querySelector("#dock-catch-btn")?.addEventListener("click", () => {
        showCatchModal = true;
        renderModals();
      });
      dockEl.querySelector("#dock-ping-btn")?.addEventListener("click", () => {
        showPingModal = true;
        renderModals();
      });
      dockEl.querySelector("#dock-players-btn")?.addEventListener("click", () => {
        sheetTab = "ALL";
        openSheet();
      });
      dockEl.querySelector("#dock-events-btn")?.addEventListener("click", () => {
        sheetTab = "EVENTS";
        openSheet();
      });
      dockEl.querySelector("#owner-pause-btn")?.addEventListener("click", () => {
        if (snap.game.id) void api.pauseGame(snap.game.id);
      });
      dockEl.querySelector("#owner-resume-btn")?.addEventListener("click", () => {
        if (snap.game.id) void api.resumeGame(snap.game.id);
      });
      dockEl.querySelector("#owner-finish-btn")?.addEventListener("click", () => {
        if (snap.game.id) void api.finishGame(snap.game.id);
      });
    }

    // Mock GPS floating control (only when debug_mode is true)
    const mockSlot = container.querySelector("#mock-gps-slot");
    if (mockSlot && st.clientConfig.debug_mode) {
      mockSlot.innerHTML = showMockPanel
        ? `
          <div class="card-elevated" style="width:240px;padding:12px;display:flex;flex-direction:column;gap:8px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <strong style="font-size:12px;">Mock GPS (Debug)</strong>
              <button class="btn btn-ghost btn-sm" id="mock-close" style="min-height:28px;padding:2px 6px;">${svgIcon("close", 13)}</button>
            </div>
            <div style="font-size:11px;color:var(--text-secondary);">Haritaya dokunarak konum tasiyabilirsiniz.</div>
            <button class="btn btn-ghost btn-sm" id="mock-route-btn">${routePlaybackTimer ? "Rotayi Durdur" : "Rota Oynat"}</button>
            <button class="btn btn-ghost btn-sm" id="mock-ws-drop">${actions.ws.simulateLoss ? "Baglantiyi Ac" : "Paket Kaybi Simule Et"}</button>
          </div>
        `
        : `<button class="btn btn-ghost btn-sm" id="mock-open" style="background:var(--bg-glass);">${svgIcon("settings", 14)} Debug GPS</button>`;

      mockSlot.querySelector("#mock-open")?.addEventListener("click", () => {
        showMockPanel = true;
        updateHudAndMap();
      });
      mockSlot.querySelector("#mock-close")?.addEventListener("click", () => {
        showMockPanel = false;
        updateHudAndMap();
      });
      mockSlot.querySelector("#mock-ws-drop")?.addEventListener("click", () => {
        actions.ws.simulateLoss = !actions.ws.simulateLoss;
        updateHudAndMap();
      });
      mockSlot.querySelector("#mock-route-btn")?.addEventListener("click", () => {
        if (routePlaybackTimer) {
          clearInterval(routePlaybackTimer);
          routePlaybackTimer = null;
        } else {
          let step = 0;
          routePlaybackTimer = window.setInterval(() => {
            const cur = store.get().lastGpsReading;
            const baseLat = cur?.lat ?? snap.area?.center_lat ?? 39.9035;
            const baseLng = cur?.lng ?? snap.area?.center_lng ?? 32.861;
            const angle = (step * Math.PI) / 6;
            actions.gps.setMockPosition(baseLat + Math.sin(angle) * 0.0002, baseLng + Math.cos(angle) * 0.0002);
            step += 1;
          }, 2500);
        }
        updateHudAndMap();
      });
    }

    if (sheetOpen) {
      openSheet();
    }
  }

  function openSheet(): void {
    const st = store.get();
    if (!st.snapshot || !st.user) return;
    sheetOpen = true;
    sheetCleanup?.();
    const host = container.querySelector("#sheet-host") as HTMLElement;
    sheetCleanup = mountBottomSheet(
      host,
      st.snapshot,
      st.user.id,
      sheetTab,
      (t) => {
        sheetTab = t;
      },
      {
        onClose: () => {
          sheetOpen = false;
          sheetCleanup?.();
          sheetCleanup = null;
        },
        onSendChat: (text, reactionIcon) => {
          actions.ws.send({ type: "chat:send", message: text, reaction_icon: reactionIcon });
        },
        onCatchPlayer: (targetUserId) => {
          actions.ws.send({ type: "game:catch_attempt", target_user_id: targetUserId });
        },
        onReportPlayer: (targetUserId, displayName) => {
          const reason = window.prompt(`${displayName} hakkinda sikayet nedeni:`);
          if (reason && reason.trim()) {
            void api.submitReport(targetUserId, "GAMEPLAY_ABUSE", reason.trim(), st.snapshot?.room.id);
          }
        },
      }
    );
  }

  function renderModals(): void {
    const modalHost = container.querySelector("#modal-host") as HTMLElement;
    const st = store.get();
    if (!st.snapshot || !st.user) return;
    const snap = st.snapshot;

    if (showPingModal) {
      const templates: string[] = snap.game.config_snapshot?.ping?.quick_templates || [
        "Buradayim",
        "Tehlike yakin",
        "Yardim gerekli",
      ];
      modalHost.innerHTML = `
        <div class="modal-overlay" id="ping-modal-bg">
          <div class="modal-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <strong>${tr.game.pingBtn}</strong>
              <button class="btn btn-ghost btn-sm" id="close-ping">${svgIcon("close", 15)}</button>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;">
              ${templates
                .map(
                  (tpl, idx) =>
                    `<button class="btn btn-ghost btn-sm" data-ping-tpl="${idx}">${escapeHtml(tpl)}</button>`
                )
                .join("")}
            </div>
            <form id="custom-ping-form" style="display:flex;gap:8px;">
              <input class="input" id="custom-ping-text" maxlength="80" placeholder="Kisa sinyal mesaji (istege bagli)" />
              <button class="btn btn-primary btn-sm" type="submit">${svgIcon("radio", 15)} Gonder</button>
            </form>
          </div>
        </div>
      `;
      modalHost.querySelector("#close-ping")?.addEventListener("click", () => {
        showPingModal = false;
        renderModals();
      });
      modalHost.querySelectorAll<HTMLButtonElement>("[data-ping-tpl]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const idx = Number(btn.dataset.pingTpl);
          actions.ws.send({ type: "game:ping", message: templates[idx] || "" });
          showPingModal = false;
          renderModals();
        });
      });
      modalHost.querySelector("#custom-ping-form")?.addEventListener("submit", (e) => {
        e.preventDefault();
        const text = (modalHost.querySelector("#custom-ping-text") as HTMLInputElement).value.trim();
        actions.ws.send({ type: "game:ping", message: text });
        showPingModal = false;
        renderModals();
      });
      return;
    }

    if (showCatchModal) {
      const hiders = snap.players.filter((p) => p.role === "HIDER" && p.player_status === "ACTIVE");
      modalHost.innerHTML = `
        <div class="modal-overlay" id="catch-modal-bg">
          <div class="modal-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <strong>Yakalama Hedefi Sec</strong>
              <button class="btn btn-ghost btn-sm" id="close-catch">${svgIcon("close", 15)}</button>
            </div>
            <div style="font-size:12px;color:var(--text-secondary);">
              Yakalama sunucu tarafinda GPS guncelligi ve Haversine mesafesi ile dogrulanir.
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;">
              ${
                hiders
                  .map(
                    (h) => `
                  <div class="player-row">
                    <span>${escapeHtml(h.display_name)} (${escapeHtml(h.marker_variant)})</span>
                    <button class="btn btn-seeker btn-sm" data-try-catch="${h.user_id}">
                      ${svgIcon("target", 14)} ${tr.game.catchBtn}
                    </button>
                  </div>
                `
                  )
                  .join("") || `<div style="color:var(--text-secondary);">Aktif kacak kalmadi.</div>`
              }
            </div>
          </div>
        </div>
      `;
      modalHost.querySelector("#close-catch")?.addEventListener("click", () => {
        showCatchModal = false;
        renderModals();
      });
      modalHost.querySelectorAll<HTMLButtonElement>("[data-try-catch]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const tid = Number(btn.dataset.tryCatch);
          actions.ws.send({ type: "game:catch_attempt", target_user_id: tid });
          showCatchModal = false;
          renderModals();
        });
      });
      return;
    }

    if (selectedPlayerCard) {
      const p = selectedPlayerCard;
      modalHost.innerHTML = `
        <div class="modal-overlay" id="player-card-bg">
          <div class="modal-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <strong>${escapeHtml(p.display_name)}</strong>
              <button class="btn btn-ghost btn-sm" id="close-pcard">${svgIcon("close", 15)}</button>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <span class="pill">${tr.game.roles[p.role] || p.role}</span>
              <span class="pill">Kod: ${escapeHtml(p.marker_variant)}</span>
              <span class="pill">${p.is_connected ? "Bagli" : "Baglanti Kesik"}</span>
            </div>
            <div style="font-size:12px;color:var(--text-secondary);">
              Son gorulme: ${new Date(p.last_seen_at).toLocaleTimeString("tr-TR")}
            </div>
          </div>
        </div>
      `;
      modalHost.querySelector("#close-pcard")?.addEventListener("click", () => {
        selectedPlayerCard = null;
        renderModals();
      });
      return;
    }

    modalHost.innerHTML = "";
  }

  // Countdown tick timer every 1s based on server phase_ends_at
  const clockInterval = window.setInterval(() => {
    const snap = store.get().snapshot;
    const timerEl = container.querySelector("#hud-timer");
    if (!timerEl || !snap) return;
    if (!snap.game.phase_ends_at || snap.game.status === "PAUSED") {
      timerEl.textContent = snap.game.status === "PAUSED" ? "DURAK" : "--:--";
      return;
    }
    const diffSec = Math.max(0, Math.floor((new Date(snap.game.phase_ends_at).getTime() - Date.now()) / 1000));
    const mm = String(Math.floor(diffSec / 60)).padStart(2, "0");
    const ss = String(diffSec % 60).padStart(2, "0");
    timerEl.textContent = `${mm}:${ss}`;
  }, 500);

  container.querySelector("#hud-center-btn")?.addEventListener("click", () => {
    const reading = store.get().lastGpsReading;
    if (reading && mapCtrl) {
      mapCtrl.centerOn(reading.lat, reading.lng);
    }
  });

  container.querySelector("#hud-mute-btn")?.addEventListener("click", () => {
    setSoundMuted(!isSoundMuted());
    const btn = container.querySelector("#hud-mute-btn");
    if (btn) btn.innerHTML = svgIcon(isSoundMuted() ? "volumeOff" : "volumeOn", 15);
  });

  container.querySelector("#hud-leave-btn")?.addEventListener("click", actions.onLeaveRoom);

  updateHudAndMap();
  setTimeout(() => mapCtrl?.invalidateSize(), 150);

  const unsub = store.subscribe((st) => {
    if (st.screen !== "GAME") return;
    updateHudAndMap();
  });

  return () => {
    unsub();
    clearInterval(clockInterval);
    if (routePlaybackTimer) clearInterval(routePlaybackTimer);
    sheetCleanup?.();
    mapCtrl?.destroy();
  };
}
