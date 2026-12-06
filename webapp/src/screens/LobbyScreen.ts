import { api } from "../api/client";
import { tr } from "../i18n/tr";
import { GameMapController } from "../map/GameMap";
import { escapeHtml, renderPlayerBadgeSvg } from "../map/markers";
import { store } from "../state/store";
import type { RoomSnapshot } from "../types/models";
import { svgIcon } from "../utils/icons";

export function renderLobbyScreen(
  container: HTMLElement,
  onProceedToGame: () => void,
  onLeave: () => void
): () => void {
  let mapCtrl: GameMapController | null = null;
  let errorMsg = "";
  let copied = false;

  function render(): void {
    const { snapshot, user, clientConfig } = store.get();
    if (!snapshot || !user) return;

    const isOwner = snapshot.room.owner_user_id === user.id;
    const selfPlayer = snapshot.players.find((p) => p.user_id === user.id);
    const isReady = selfPlayer?.player_status === "READY";
    const cfgGen = snapshot.game.config_snapshot?.general || {};
    const cfgCap = snapshot.game.config_snapshot?.capture || {};

    container.innerHTML = `
      <div class="screen">
        <div class="scroll-area" style="padding-bottom:calc(104px + var(--safe-bottom));">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <button class="btn btn-ghost btn-sm" id="lobby-leave-btn">${svgIcon("back", 16)} ${tr.leave}</button>
            <div style="text-align:center;">
              <div style="font-weight:700;font-size:16px;">${escapeHtml(snapshot.room.title)}</div>
              <div style="font-size:12px;color:var(--text-secondary);font-family:var(--font-mono);">${tr.lobby.codeLabel}: ${escapeHtml(snapshot.room.code)}</div>
            </div>
            <span class="pill pill-info">${escapeHtml(snapshot.room.game_mode)}</span>
          </div>

          ${
            errorMsg
              ? `<div class="card" style="border-color:rgba(239,68,68,0.45);color:#FCA5A5;">${svgIcon("alert", 15)} ${escapeHtml(errorMsg)}</div>`
              : ""
          }

          <div class="card" style="padding:10px;">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
              <span class="label" style="margin:0;">${tr.lobby.areaPreview}: ${escapeHtml(snapshot.area?.name || "-")}</span>
              <button class="btn btn-ghost btn-sm" id="copy-invite-btn">
                ${svgIcon(copied ? "check" : "copy", 14)} ${copied ? tr.lobby.copied : tr.lobby.copyInvite}
              </button>
            </div>
            <div id="lobby-map-preview" style="height:170px;border-radius:10px;overflow:hidden;border:1px solid var(--border-subtle);"></div>
          </div>

          ${
            snapshot.room.game_mode === "TEAM" && !cfgGen.auto_team_assign
              ? `<div class="card">
                   <div class="label">${tr.lobby.teamTitle}</div>
                   <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
                     <button class="btn ${selfPlayer?.team === "HUNTERS" ? "btn-seeker" : "btn-ghost"}" id="team-hunters">${tr.lobby.hunters}</button>
                     <button class="btn ${selfPlayer?.team === "HIDERS" ? "btn-hider" : "btn-ghost"}" id="team-hiders">${tr.lobby.hiders}</button>
                   </div>
                 </div>`
              : ""
          }

          <div class="card">
            <div class="label">${tr.lobby.playersTitle} (${snapshot.players.length}/${snapshot.room.max_players})</div>
            <div style="display:flex;flex-direction:column;gap:8px;">
              ${snapshot.players
                .map((p) => {
                  const isSelf = p.user_id === user.id;
                  const ready = p.player_status === "READY";
                  return `
                    <div class="player-row">
                      <div style="display:flex;align-items:center;gap:10px;">
                        ${renderPlayerBadgeSvg(p.marker_variant, p.role, isSelf, 28)}
                        <div>
                          <div style="font-weight:600;">${escapeHtml(p.display_name)} ${p.user_id === snapshot.room.owner_user_id ? "(Sahip)" : ""}</div>
                          <div style="font-size:11px;color:var(--text-secondary);">Kod: ${escapeHtml(p.marker_variant)}</div>
                        </div>
                      </div>
                      <span class="pill ${ready ? "pill-hider" : ""}">${ready ? tr.lobby.ready : tr.lobby.waiting}</span>
                    </div>
                  `;
                })
                .join("")}
            </div>
          </div>

          <div class="card">
            <div class="label">${tr.lobby.rulesSummary}</div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;">
              <span class="pill">Sure: ${cfgGen.game_duration_minutes ?? 20} dk</span>
              <span class="pill">Saklanma: ${cfgGen.hiding_duration_seconds ?? 45} sn</span>
              <span class="pill">Yakalama: ${cfgCap.capture_distance_meters ?? 12} m</span>
              <span class="pill">Enfeksiyon: ${cfgGen.infection_enabled ? "Acik" : "Kapali"}</span>
            </div>
          </div>
        </div>

        <div class="bottom-nav" style="flex-direction:column;gap:8px;">
          ${
            isOwner
              ? `<button class="btn btn-primary btn-block" id="start-game-btn">${svgIcon("play", 18)} ${tr.lobby.startGame}</button>`
              : `<button class="btn ${isReady ? "btn-hider" : "btn-primary"} btn-block" id="ready-btn">
                   ${svgIcon("checkCircle", 18)} ${isReady ? tr.lobby.ready : tr.lobby.toggleReady}
                 </button>
                 <div style="text-align:center;font-size:12px;color:var(--text-secondary);">${tr.lobby.waitingOwner}</div>`
          }
        </div>
      </div>
    `;

    const mapEl = container.querySelector("#lobby-map-preview") as HTMLElement | null;
    if (mapEl) {
      mapCtrl?.destroy();
      mapCtrl = new GameMapController(mapEl, clientConfig.map_tile_url, clientConfig.map_tile_attribution);
      mapCtrl.renderArea(snapshot.area);
    }

    container.querySelector("#lobby-leave-btn")?.addEventListener("click", async () => {
      try {
        await api.leaveRoom(snapshot.room.id);
      } catch {
        // ignore
      }
      onLeave();
    });

    container.querySelector("#copy-invite-btn")?.addEventListener("click", async () => {
      const inviteUrl = `${window.location.origin}/?room=${snapshot.room.code}&invite=${snapshot.room.invite_token}`;
      try {
        await navigator.clipboard.writeText(inviteUrl);
        copied = true;
        render();
        setTimeout(() => {
          copied = false;
        }, 2000);
      } catch {
        // ignore
      }
    });

    container.querySelector("#team-hunters")?.addEventListener("click", () => api.selectTeam(snapshot.room.id, "HUNTERS"));
    container.querySelector("#team-hiders")?.addEventListener("click", () => api.selectTeam(snapshot.room.id, "HIDERS"));

    container.querySelector("#ready-btn")?.addEventListener("click", async () => {
      try {
        await api.setReady(snapshot.room.id, !isReady);
      } catch (err) {
        errorMsg = err instanceof Error ? err.message : "Hata";
        render();
      }
    });

    container.querySelector("#start-game-btn")?.addEventListener("click", async () => {
      const btn = container.querySelector("#start-game-btn") as HTMLButtonElement;
      btn.disabled = true;
      try {
        await api.startGame(snapshot.room.id);
        onProceedToGame();
      } catch (err) {
        errorMsg = err instanceof Error ? err.message : "Oyun baslatilamadi";
        render();
      }
    });
  }

  render();
  const unsub = store.subscribe((st, ) => {
    if (st.screen !== "LOBBY") return;
    if (st.snapshot && st.snapshot.room.status !== "LOBBY") {
      onProceedToGame();
      return;
    }
    render();
  });

  return () => {
    unsub();
    mapCtrl?.destroy();
  };
}
