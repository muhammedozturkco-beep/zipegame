import L from "leaflet";
import { adminApi } from "../api/adminApi";
import { openConfirmModal } from "../components/ConfirmModal";
import { esc, icon } from "../utils/icons";

export async function renderOverviewScreen(container: HTMLElement): Promise<void> {
  container.innerHTML = `<div class="card">Genel bakis verileri yukleniyor...</div>`;
  try {
    const { metrics } = await adminApi.getDashboard();
    const cards = [
      { label: "Toplam Kullanici", value: metrics.total_users, ic: "users" as const },
      { label: "Cevrimici Oyuncu", value: metrics.online_players, ic: "activity" as const },
      { label: "Aktif Oda", value: metrics.active_rooms, ic: "door" as const },
      { label: "Devam Eden Oyun", value: metrics.live_games, ic: "gamepad" as const },
      { label: "Son 24 Saat Oyun", value: metrics.games_last_24h, ic: "history" as const },
      { label: "Tamamlanan Oyun Orani", value: `%${metrics.completion_rate_percent}`, ic: "check" as const },
      { label: "Ortalama Oyun Suresi", value: `${metrics.avg_game_duration_minutes} dk`, ic: "analytics" as const },
      { label: "WebSocket Baglantisi", value: metrics.ws_connections, ic: "activity" as const },
      { label: "Sunucu Gecikmesi", value: `${metrics.server_latency_ms} ms`, ic: "health" as const },
      { label: "Uyari ve Risk Kaydi", value: metrics.warnings_and_alerts, ic: "alert" as const },
    ];

    container.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;">
        <h2 style="margin:0;font-size:18px;">Sistem Genel Bakis</h2>
        <button class="btn btn-ghost btn-sm" id="ov-refresh">${icon("refresh", 14)} Yenile</button>
      </div>
      <div class="kpi-grid">
        ${cards
          .map(
            (c) => `
          <div class="card">
            <div style="display:flex;align-items:center;justify-content:space-between;color:var(--text-secondary);">
              <span class="kpi-label">${esc(c.label)}</span>
              ${icon(c.ic, 16)}
            </div>
            <div class="kpi-value">${esc(c.value)}</div>
          </div>
        `
          )
          .join("")}
      </div>
    `;
    container.querySelector("#ov-refresh")?.addEventListener("click", () => void renderOverviewScreen(container));
  } catch (err) {
    container.innerHTML = `<div class="card" style="color:#FCA5A5;">${esc(err instanceof Error ? err.message : "Yukleme hatasi")}</div>`;
  }
}

export async function renderLiveGamesScreen(container: HTMLElement, tileUrl: string, tileAttr: string): Promise<() => void> {
  let activeOnly = true;
  let selectedGameId: string | null = null;
  let exactCoords = false;
  let liveMap: L.Map | null = null;
  let layerGroup: L.LayerGroup | null = null;

  async function load(): Promise<void> {
    const { games } = await adminApi.getGames(activeOnly);
    let snapshot: any = null;
    if (selectedGameId) {
      try {
        snapshot = await adminApi.getGameSnapshot(selectedGameId, exactCoords);
      } catch {
        snapshot = null;
      }
    }

    container.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;">
        <h2 style="margin:0;font-size:18px;">Canli Oyunlar ve Operasyon Izleme</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-sm ${activeOnly ? "btn-primary" : "btn-ghost"}" id="lg-filter-active">Sadece Aktifler</button>
          <button class="btn btn-sm ${!activeOnly ? "btn-primary" : "btn-ghost"}" id="lg-filter-all">Tumu</button>
          <button class="btn btn-ghost btn-sm" id="lg-refresh">${icon("refresh", 14)} Yenile</button>
        </div>
      </div>

      <div class="card desktop-table table-wrap">
        <table>
          <thead>
            <tr>
              <th>Oda</th>
              <th>Mod</th>
              <th>Alan</th>
              <th>Durum</th>
              <th>Oyuncular</th>
              <th>Kopuk</th>
              <th>Islemler</th>
            </tr>
          </thead>
          <tbody>
            ${
              games
                .map(
                  (g) => `
                <tr>
                  <td><strong>${esc(g.room_title)}</strong><br><span style="font-family:var(--font-mono);font-size:11px;color:var(--text-secondary);">${esc(g.room_code)}</span></td>
                  <td>${esc(g.game_mode)}</td>
                  <td>${esc(g.area_name)}</td>
                  <td><span class="pill ${g.status === "ACTIVE" ? "pill-ok" : g.status === "PAUSED" ? "pill-warn" : ""}">${esc(g.status)}</span></td>
                  <td>Ebe:${g.role_counts.seekers} / Kacak:${g.role_counts.hiders} / Izl:${g.role_counts.spectators}</td>
                  <td>${g.role_counts.disconnected}</td>
                  <td>
                    <div style="display:flex;gap:6px;flex-wrap:wrap;">
                      <button class="btn btn-primary btn-sm" data-inspect="${esc(g.game_id)}">${icon("eye", 13)} Izle</button>
                      ${
                        g.status === "PAUSED"
                          ? `<button class="btn btn-success btn-sm" data-resume="${esc(g.game_id)}">${icon("play", 13)}</button>`
                          : ["COUNTDOWN", "HIDING", "ACTIVE"].includes(g.status)
                            ? `<button class="btn btn-ghost btn-sm" data-pause="${esc(g.game_id)}">${icon("pause", 13)}</button>`
                            : ""
                      }
                      ${
                        !["FINISHED", "CANCELLED", "ABORTED"].includes(g.status)
                          ? `<button class="btn btn-danger btn-sm" data-finish="${esc(g.game_id)}">${icon("square", 13)}</button>`
                          : ""
                      }
                    </div>
                  </td>
                </tr>
              `
                )
                .join("") || `<tr><td colspan="7" style="text-align:center;color:var(--text-secondary);">Oyun kaydi bulunamadi.</td></tr>`
            }
          </tbody>
        </table>
      </div>

      <div class="mobile-cards" style="display:flex;flex-direction:column;gap:10px;">
        ${
          games
            .map(
              (g) => `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${esc(g.room_title)} (${esc(g.room_code)})</strong>
                <span class="pill">${esc(g.status)}</span>
              </div>
              <div style="font-size:12px;color:var(--text-secondary);margin:6px 0;">${esc(g.area_name)} - ${esc(g.game_mode)}</div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <button class="btn btn-primary btn-sm" data-inspect="${esc(g.game_id)}">${icon("eye", 13)} Izle</button>
                ${
                  !["FINISHED", "CANCELLED", "ABORTED"].includes(g.status)
                    ? `<button class="btn btn-danger btn-sm" data-finish="${esc(g.game_id)}">Sonlandir</button>`
                    : ""
                }
              </div>
            </div>
          `
            )
            .join("") || `<div class="card">Oyun bulunamadi.</div>`
        }
      </div>

      ${
        snapshot
          ? `
            <div class="split-grid">
              <div class="card">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px;">
                  <strong>Canli Harita: ${esc(snapshot.room.title)}</strong>
                  <button class="btn btn-sm ${exactCoords ? "btn-danger" : "btn-ghost"}" id="lg-exact-toggle">
                    ${icon("lock", 13)} ${exactCoords ? "Tam Koordinat Acik (Denetimli)" : "Yaklasik Konum (Guvenli)"}
                  </button>
                </div>
                <div id="admin-live-map" class="map-box" style="height:380px;"></div>
              </div>
              <div class="card" style="display:flex;flex-direction:column;gap:10px;">
                <strong>Oda Oyunculari & Mudahale</strong>
                <div style="display:flex;flex-direction:column;gap:8px;max-height:240px;overflow-y:auto;">
                  ${snapshot.players
                    .map(
                      (p: any) => `
                    <div style="display:flex;justify-content:space-between;align-items:center;padding:8px;background:var(--bg-elevated);border-radius:8px;">
                      <div>
                        <div style="font-weight:600;">${esc(p.display_name)}</div>
                        <div style="font-size:11px;color:var(--text-secondary);">${esc(p.role)} | ${esc(p.player_status)}</div>
                      </div>
                      <div style="display:flex;gap:4px;">
                        <button class="btn btn-ghost btn-sm" data-spec="${snapshot.room.id}:${p.user_id}" title="Izleyiciye Al">${icon("eye", 12)}</button>
                        <button class="btn btn-danger btn-sm" data-kick="${snapshot.room.id}:${p.user_id}" title="Odadan Cikar">${icon("trash", 12)}</button>
                      </div>
                    </div>
                  `
                    )
                    .join("")}
                </div>
                <form id="lg-note-form" style="display:flex;gap:6px;">
                  <input class="input" id="lg-note-input" placeholder="Odaya yonetici notu ekle..." />
                  <button class="btn btn-primary btn-sm" type="submit">Not Ekle</button>
                </form>
              </div>
            </div>
          `
          : ""
      }
    `;

    container.querySelector("#lg-filter-active")?.addEventListener("click", () => {
      activeOnly = true;
      void load();
    });
    container.querySelector("#lg-filter-all")?.addEventListener("click", () => {
      activeOnly = false;
      void load();
    });
    container.querySelector("#lg-refresh")?.addEventListener("click", () => void load());

    container.querySelectorAll<HTMLButtonElement>("[data-inspect]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedGameId = btn.dataset.inspect!;
        void load();
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-pause]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openConfirmModal({
          title: "Oyunu Duraklat",
          description: "Bu oyun tum oyuncular icin duraklatilacaktir.",
          requireReason: true,
          onConfirm: async (reason) => {
            await adminApi.pauseGame(btn.dataset.pause!, reason);
            await load();
          },
        });
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-resume]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await adminApi.resumeGame(btn.dataset.resume!, "Yonetici devam ettirdi");
        await load();
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-finish]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openConfirmModal({
          title: "Oyunu Zorla Sonlandir",
          description: "Bu islem aktif oyunu kalici olarak sonlandirir ve konum yayinini kapatir.",
          requireReason: true,
          danger: true,
          confirmLabel: "Oyunu Sonlandir",
          onConfirm: async (reason) => {
            await adminApi.finishGame(btn.dataset.finish!, reason);
            await load();
          },
        });
      });
    });

    container.querySelector("#lg-exact-toggle")?.addEventListener("click", () => {
      if (!exactCoords) {
        openConfirmModal({
          title: "Tam Koordinat Erisimi",
          description: "Oyuncularin kesin koordinatlarina erisim denetim kaydina yazilacaktir.",
          confirmLabel: "Onayla ve Goster",
          onConfirm: async () => {
            exactCoords = true;
            await load();
          },
        });
      } else {
        exactCoords = false;
        void load();
      }
    });

    container.querySelectorAll<HTMLButtonElement>("[data-spec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [rid, uid] = btn.dataset.spec!.split(":");
        openConfirmModal({
          title: "Oyuncuyu Izleyiciye Al",
          description: "Oyuncunun konum paylasimi durdurulacak ve izleyici rolune gecirilecektir.",
          requireReason: true,
          onConfirm: async (reason) => {
            await adminApi.spectatePlayer(rid, Number(uid), reason);
            await load();
          },
        });
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-kick]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [rid, uid] = btn.dataset.kick!.split(":");
        openConfirmModal({
          title: "Oyuncuyu Odadan Cikar",
          description: "Oyuncu odadan cikarilacaktir.",
          requireReason: true,
          danger: true,
          onConfirm: async (reason) => {
            await adminApi.kickPlayer(rid, Number(uid), reason);
            await load();
          },
        });
      });
    });

    container.querySelector("#lg-note-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const val = (container.querySelector("#lg-note-input") as HTMLInputElement).value.trim();
      if (!val || !snapshot) return;
      await adminApi.setRoomNote(snapshot.room.id, val);
      await load();
    });

    // Render live map if inspecting
    if (snapshot) {
      const mapEl = container.querySelector("#admin-live-map") as HTMLElement | null;
      if (mapEl) {
        liveMap?.remove();
        liveMap = L.map(mapEl).setView([snapshot.area?.center_lat || 39.9035, snapshot.area?.center_lng || 32.861], 15);
        L.tileLayer(tileUrl, { attribution: tileAttr, maxZoom: 19 }).addTo(liveMap);
        layerGroup = L.layerGroup().addTo(liveMap);

        if (snapshot.area?.geometry_type === "POLYGON") {
          const ring = snapshot.area.geometry_json?.coordinates?.[0] || [];
          L.polygon(ring.map(([lng, lat]: number[]) => [lat, lng]), { color: "#38BDF8", weight: 2, fillOpacity: 0.08 }).addTo(layerGroup);
        }
        for (const loc of snapshot.locations || []) {
          const p = snapshot.players.find((pl: any) => pl.user_id === loc.user_id);
          const color = p?.role === "SEEKER" ? "#EF4444" : "#10B981";
          L.circleMarker([loc.lat, loc.lng], {
            radius: loc.approximate ? 16 : 8,
            color,
            fillColor: color,
            fillOpacity: loc.approximate ? 0.25 : 0.85,
          })
            .bindTooltip(`${p?.display_name || loc.user_id} (${loc.approximate ? "Yaklasik" : "Tam"})`)
            .addTo(layerGroup);
        }
      }
    }
  }

  await load();
  return () => {
    liveMap?.remove();
  };
}
