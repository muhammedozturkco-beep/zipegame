import { tr } from "../i18n/tr";
import { escapeHtml, renderPlayerBadgeSvg } from "../map/markers";
import type { RoomSnapshot } from "../types/models";
import { svgIcon } from "../utils/icons";

export type SheetTab = "ALL" | "TEAM" | "CAUGHT" | "EVENTS";

export interface BottomSheetCallbacks {
  onClose: () => void;
  onSendChat: (text: string, reactionIcon?: string) => void;
  onCatchPlayer: (targetUserId: number) => void;
  onReportPlayer: (targetUserId: number, displayName: string) => void;
}

export function mountBottomSheet(
  host: HTMLElement,
  snapshot: RoomSnapshot,
  selfUserId: number,
  activeTab: SheetTab,
  onTabChange: (t: SheetTab) => void,
  callbacks: BottomSheetCallbacks
): () => void {
  const backdrop = document.createElement("div");
  backdrop.className = "sheet-backdrop";

  const sheet = document.createElement("div");
  sheet.className = "bottom-sheet";
  backdrop.appendChild(sheet);

  // Touch drag-to-close gesture on handle
  let startY = 0;
  let currentOffset = 0;

  const selfPlayer = snapshot.players.find((p) => p.user_id === selfUserId);
  const canCatch =
    selfPlayer?.role === "SEEKER" &&
    selfPlayer.player_status === "ACTIVE" &&
    snapshot.game.status === "ACTIVE";
  const isSpectator = selfPlayer?.role === "SPECTATOR";

  function renderContent(): void {
    const filteredPlayers = snapshot.players.filter((p) => {
      if (activeTab === "TEAM") {
        return selfPlayer && p.role === selfPlayer.role && p.team === selfPlayer.team;
      }
      if (activeTab === "CAUGHT") {
        return p.player_status === "CAUGHT" || p.player_status === "ELIMINATED" || p.caught_at !== null;
      }
      return true;
    });

    sheet.innerHTML = `
      <div class="sheet-handle" id="sheet-drag-handle" aria-label="Cekmeceyi surukle"></div>
      <div style="display:flex;align-items:center;justify-content:space-between;">
        <strong style="font-size:16px;">${tr.game.playersBtn} (${snapshot.players.length})</strong>
        <button class="btn btn-ghost btn-sm" id="sheet-close-btn">${svgIcon("close", 16)} ${tr.close}</button>
      </div>
      <div class="tab-row">
        <button class="tab-btn ${activeTab === "ALL" ? "active" : ""}" data-tab="ALL">${tr.game.tabs.all}</button>
        <button class="tab-btn ${activeTab === "TEAM" ? "active" : ""}" data-tab="TEAM">${tr.game.tabs.team}</button>
        <button class="tab-btn ${activeTab === "CAUGHT" ? "active" : ""}" data-tab="CAUGHT">${tr.game.tabs.caught}</button>
        <button class="tab-btn ${activeTab === "EVENTS" ? "active" : ""}" data-tab="EVENTS">${tr.game.tabs.events}</button>
      </div>
      <div id="sheet-body" style="overflow-y:auto;max-height:46dvh;display:flex;flex-direction:column;gap:8px;">
        ${
          activeTab === "EVENTS"
            ? renderEventsList(snapshot)
            : filteredPlayers
                .map((p) => {
                  const isSelf = p.user_id === selfUserId;
                  const roleLabel = tr.game.roles[p.role] || p.role;
                  const rolePillClass =
                    p.role === "SEEKER" ? "pill-seeker" : p.role === "HIDER" ? "pill-hider" : "";
                  const showCatchBtn =
                    canCatch && !isSelf && p.role === "HIDER" && p.player_status === "ACTIVE";
                  return `
                    <div class="player-row">
                      <div style="display:flex;align-items:center;gap:10px;min-width:0;">
                        ${renderPlayerBadgeSvg(p.marker_variant, p.role, isSelf, 30)}
                        <div style="min-width:0;">
                          <div style="font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                            ${escapeHtml(p.display_name)} ${isSelf ? "(Sen)" : ""}
                          </div>
                          <div style="display:flex;align-items:center;gap:6px;margin-top:3px;flex-wrap:wrap;">
                            <span class="pill ${rolePillClass}">${roleLabel}</span>
                            <span class="pill">${p.is_connected ? "Cevrimici" : "Baglanti Kesik"}</span>
                          </div>
                        </div>
                      </div>
                      <div style="display:flex;align-items:center;gap:6px;">
                        ${
                          showCatchBtn
                            ? `<button class="btn btn-seeker btn-sm" data-catch="${p.user_id}">${svgIcon("target", 14)} ${tr.game.catchBtn}</button>`
                            : ""
                        }
                        ${
                          !isSelf
                            ? `<button class="btn btn-ghost btn-sm" data-report="${p.user_id}" data-name="${escapeHtml(p.display_name)}" title="${tr.game.reportBtn}">${svgIcon("flag", 14)}</button>`
                            : ""
                        }
                      </div>
                    </div>
                  `;
                })
                .join("") || `<div class="card" style="text-align:center;color:var(--text-secondary);">Kayit bulunamadi.</div>`
        }
      </div>
      ${
        isSpectator
          ? `<div style="display:flex;gap:6px;flex-wrap:wrap;">
               <button class="btn btn-ghost btn-sm" data-react="eye">${svgIcon("eye", 14)} Izliyorum</button>
               <button class="btn btn-ghost btn-sm" data-react="shield">${svgIcon("shield", 14)} Iyi Hamle</button>
               <button class="btn btn-ghost btn-sm" data-react="target">${svgIcon("target", 14)} Yakalaniyor</button>
             </div>`
          : ""
      }
      <form id="sheet-chat-form" style="display:flex;gap:8px;">
        <input class="input" id="sheet-chat-input" maxlength="160" placeholder="${tr.game.sendChatPlaceholder}" />
        <button class="btn btn-primary btn-sm" type="submit">${svgIcon("send", 15)}</button>
      </form>
    `;

    sheet.querySelector("#sheet-close-btn")?.addEventListener("click", callbacks.onClose);
    sheet.querySelectorAll<HTMLButtonElement>("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.dataset.tab as SheetTab;
        onTabChange(activeTab);
        renderContent();
      });
    });

    sheet.querySelectorAll<HTMLButtonElement>("[data-catch]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tid = Number(btn.dataset.catch);
        if (tid) callbacks.onCatchPlayer(tid);
      });
    });

    sheet.querySelectorAll<HTMLButtonElement>("[data-report]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tid = Number(btn.dataset.report);
        const name = btn.dataset.name || "Oyuncu";
        if (tid) callbacks.onReportPlayer(tid, name);
      });
    });

    sheet.querySelectorAll<HTMLButtonElement>("[data-react]").forEach((btn) => {
      btn.addEventListener("click", () => {
        callbacks.onSendChat(btn.textContent?.trim() || "Tepki", btn.dataset.react);
      });
    });

    const form = sheet.querySelector("#sheet-chat-form") as HTMLFormElement | null;
    const input = sheet.querySelector("#sheet-chat-input") as HTMLInputElement | null;
    form?.addEventListener("submit", (e) => {
      e.preventDefault();
      const val = input?.value.trim() || "";
      if (!val) return;
      callbacks.onSendChat(val);
      if (input) input.value = "";
    });

    const handle = sheet.querySelector("#sheet-drag-handle");
    handle?.addEventListener("touchstart", (e: Event) => {
      const te = e as TouchEvent;
      startY = te.touches[0].clientY;
    });
    handle?.addEventListener("touchmove", (e: Event) => {
      const te = e as TouchEvent;
      const dy = te.touches[0].clientY - startY;
      if (dy > 0) {
        currentOffset = dy;
        sheet.style.transform = `translateY(${dy}px)`;
      }
    });
    handle?.addEventListener("touchend", () => {
      if (currentOffset > 90) {
        callbacks.onClose();
      } else {
        sheet.style.transform = "";
      }
      currentOffset = 0;
    });
  }

  renderContent();

  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) callbacks.onClose();
  });

  host.appendChild(backdrop);
  return () => backdrop.remove();
}

function renderEventsList(snapshot: RoomSnapshot): string {
  const list = [...snapshot.events].reverse();
  if (list.length === 0) {
    return `<div class="card" style="text-align:center;color:var(--text-secondary);">Henuz olay kaydi yok.</div>`;
  }
  return list
    .map((ev) => {
      const time = new Date(ev.created_at).toLocaleTimeString("tr-TR", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      let summary = ev.event_type;
      if (ev.event_type === "chat:message") {
        summary = `${escapeHtml(String(ev.payload.display_name || "Oyuncu"))}: ${escapeHtml(String(ev.payload.message || ""))}`;
      } else if (ev.event_type === "game:caught") {
        summary = `Yakalama gerceklesti (${ev.payload.distance_meters ?? "?"} m). Kalan kacak: ${ev.payload.remaining_hiders ?? "?"}`;
      } else if (ev.event_type === "game:checkpoint_claimed") {
        summary = `Checkpoint ulasildi: ${escapeHtml(String(ev.payload.checkpoint_name || ""))}`;
      } else if (ev.event_type === "game:started") {
        summary = "Oyun basladi.";
      } else if (ev.event_type === "game:finished") {
        summary = `Oyun sonuclandi (${escapeHtml(String(ev.payload.finish_reason || ""))}).`;
      }
      return `
        <div class="player-row" style="justify-content:flex-start;">
          <span class="pill" style="font-family:var(--font-mono);font-size:11px;">${time}</span>
          <span style="font-size:13px;">${summary}</span>
        </div>
      `;
    })
    .join("");
}
