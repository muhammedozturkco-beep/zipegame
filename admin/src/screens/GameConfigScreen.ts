import { adminApi } from "../api/adminApi";
import { openConfirmModal } from "../components/ConfirmModal";
import { esc, icon } from "../utils/icons";

export async function renderGameConfigScreen(container: HTMLElement, modesOnly = false): Promise<void> {
  const [{ configs }, { games }] = await Promise.all([adminApi.getConfigs(), adminApi.getGames(true)]);
  if (configs.length === 0) {
    container.innerHTML = `<div class="card">Ayar profili bulunamadi.</div>`;
    return;
  }

  let selectedId = configs[0].id;
  let draftSettings: Record<string, any> = JSON.parse(JSON.stringify(configs[0].settings_json));
  let originalSettings: Record<string, any> = JSON.parse(JSON.stringify(configs[0].settings_json));
  let versions: any[] = [];
  let statusMsg = "";
  let errorMsg = "";
  let saving = false;

  async function loadVersions(): Promise<void> {
    const res = await adminApi.getConfigVersions(selectedId);
    versions = res.versions;
  }

  await loadVersions();

  function selectProfile(id: number): void {
    const cfg = configs.find((c) => c.id === id);
    if (!cfg) return;
    selectedId = cfg.id;
    draftSettings = JSON.parse(JSON.stringify(cfg.settings_json));
    originalSettings = JSON.parse(JSON.stringify(cfg.settings_json));
    statusMsg = "";
    errorMsg = "";
    void loadVersions().then(render);
  }

  function computeDiffSummary(): string[] {
    const diffs: string[] = [];
    for (const group of Object.keys(draftSettings)) {
      for (const k of Object.keys(draftSettings[group] || {})) {
        const beforeVal = JSON.stringify(originalSettings[group]?.[k]);
        const afterVal = JSON.stringify(draftSettings[group]?.[k]);
        if (beforeVal !== afterVal) {
          diffs.push(`${group}.${k}: ${beforeVal} -> ${afterVal}`);
        }
      }
    }
    return diffs;
  }

  function render(): void {
    const currentCfg = configs.find((c) => c.id === selectedId)!;
    const gen = draftSettings.general || {};
    const cap = draftSettings.capture || {};
    const loc = draftSettings.location || {};
    const ping = draftSettings.ping || {};
    const sz = draftSettings.safe_zone || {};
    const cp = draftSettings.checkpoint || {};
    const audio = draftSettings.audio_haptic || {};
    const endc = draftSettings.end_conditions || {};

    if (modesOnly) {
      container.innerHTML = `
        <h2 style="margin:0;font-size:18px;">Oyun Modlari ve Profiller</h2>
        <div class="kpi-grid">
          ${configs
            .map(
              (c) => `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${esc(c.name)}</strong>
                ${c.is_default ? `<span class="pill pill-ok">Varsayilan</span>` : `<span class="pill">v${c.version}</span>`}
              </div>
              <p style="font-size:12px;color:var(--text-secondary);margin:8px 0;">${esc(c.description)}</p>
              <div style="display:flex;flex-wrap:wrap;gap:6px;">
                <span class="pill">${esc(c.settings_json?.general?.default_mode)}</span>
                <span class="pill">${c.settings_json?.general?.game_duration_minutes} dk</span>
                <span class="pill">Enfeksiyon: ${c.settings_json?.general?.infection_enabled ? "Acik" : "Kapali"}</span>
              </div>
            </div>
          `
            )
            .join("")}
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;">
        <h2 style="margin:0;font-size:18px;">Oyun Ayarlari Merkezi (v${currentCfg.version})</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${configs
            .map(
              (c) => `
            <button class="btn btn-sm ${c.id === selectedId ? "btn-primary" : "btn-ghost"}" data-cfg="${c.id}">
              ${esc(c.name)} ${c.is_default ? "(Varsayilan)" : ""}
            </button>
          `
            )
            .join("")}
        </div>
      </div>

      ${statusMsg ? `<div class="card" style="border-color:rgba(16,185,129,0.5);color:#6EE7B7;">${esc(statusMsg)}</div>` : ""}
      ${errorMsg ? `<div class="card" style="border-color:rgba(239,68,68,0.5);color:#FCA5A5;">${esc(errorMsg)}</div>` : ""}

      <form id="cfg-form" style="display:flex;flex-direction:column;gap:14px;">
        <div class="card">
          <strong>1. Genel Ayarlar</strong>
          <div class="form-grid" style="margin-top:10px;">
            <div>
              <label class="label">Varsayilan Mod</label>
              <select class="select" data-path="general.default_mode">
                <option value="SOLO" ${gen.default_mode === "SOLO" ? "selected" : ""}>Tekli (SOLO)</option>
                <option value="TEAM" ${gen.default_mode === "TEAM" ? "selected" : ""}>Takimli (TEAM)</option>
                <option value="INFECTION" ${gen.default_mode === "INFECTION" ? "selected" : ""}>Enfeksiyon (INFECTION)</option>
              </select>
            </div>
            ${numField("Minimum Oyuncu", "general.min_players", gen.min_players, 2, 100)}
            ${numField("Maksimum Oyuncu", "general.max_players", gen.max_players, 2, 200)}
            ${numField("Oyun Suresi (dk)", "general.game_duration_minutes", gen.game_duration_minutes, 1, 240)}
            ${numField("Hazirlik Geri Sayimi (sn)", "general.countdown_seconds", gen.countdown_seconds, 3, 120)}
            ${numField("Saklanma Suresi (sn)", "general.hiding_duration_seconds", gen.hiding_duration_seconds, 0, 600)}
            ${numField("Ebe Sayisi", "general.seeker_count", gen.seeker_count, 1, 20)}
            ${checkField("Otomatik Takim", "general.auto_team_assign", gen.auto_team_assign)}
            ${checkField("Izleyici Modu", "general.spectator_mode_enabled", gen.spectator_mode_enabled)}
            ${checkField("Enfeksiyon Modu", "general.infection_enabled", gen.infection_enabled)}
            ${checkField("Yeniden Katilma", "general.rejoin_enabled", gen.rejoin_enabled)}
          </div>
        </div>

        <div class="card">
          <strong>2. Yakalama ve Konum Paylasimi</strong>
          <div class="form-grid" style="margin-top:10px;">
            ${numField("Yakalama Mesafesi (m)", "capture.capture_distance_meters", cap.capture_distance_meters, 2, 100)}
            ${numField("Max GPS Dogruluk (m)", "capture.max_gps_accuracy_meters", cap.max_gps_accuracy_meters, 5, 250)}
            ${numField("Konum Guncelligi (sn)", "capture.max_location_age_seconds", cap.max_location_age_seconds, 3, 120)}
            ${numField("Deneme Bekleme (sn)", "capture.attempt_cooldown_seconds", cap.attempt_cooldown_seconds, 1, 60)}
            ${numField("Konum Gonderim Araligi (sn)", "location.target_interval_seconds", loc.target_interval_seconds, 1, 30)}
            ${numField("Konum Zaman Asimi (sn)", "location.location_timeout_seconds", loc.location_timeout_seconds, 5, 180)}
            ${checkField("Takim Ici Gorunurluk", "location.teammate_visibility", loc.teammate_visibility)}
            ${checkField("Kacak Ebeyi Gorur", "location.hider_sees_seeker", loc.hider_sees_seeker)}
            ${checkField("Ebe Kacagi Gorur (Dikkat)", "location.seeker_sees_hider", loc.seeker_sees_hider)}
            ${checkField("Oyun Sonu Konum Sil", "location.delete_locations_after_game", loc.delete_locations_after_game)}
          </div>
        </div>

        <div class="card">
          <strong>3. Sinyal, Safe Zone ve Checkpoint</strong>
          <div class="form-grid" style="margin-top:10px;">
            ${checkField("Sinyal/Ping Aktif", "ping.enabled", ping.enabled)}
            ${numField("Ping Bekleme (sn)", "ping.cooldown_per_player_seconds", ping.cooldown_per_player_seconds, 5, 600)}
            ${numField("Yaklasik Alan Yaricapi (m)", "ping.approximate_radius_meters", ping.approximate_radius_meters, 10, 500)}
            ${checkField("Tam Konum Pingi", "ping.exact_location", ping.exact_location)}
            ${checkField("Safe Zone Aktif", "safe_zone.enabled", sz.enabled)}
            ${numField("Baslama Yuzdesi (%)", "safe_zone.start_after_percent", sz.start_after_percent, 0, 95)}
            ${numField("Ilk Yaricap (m)", "safe_zone.initial_radius_meters", sz.initial_radius_meters, 50, 10000)}
            ${numField("Son Yaricap (m)", "safe_zone.final_radius_meters", sz.final_radius_meters, 10, 2000)}
            ${numField("Daralma Araligi (sn)", "safe_zone.shrink_interval_seconds", sz.shrink_interval_seconds, 10, 600)}
            ${checkField("Checkpoint Aktif", "checkpoint.enabled", cp.enabled)}
            ${numField("Esanli Checkpoint", "checkpoint.max_active_checkpoints", cp.max_active_checkpoints, 1, 10)}
            ${numField("Checkpoint Yaricap (m)", "checkpoint.radius_meters", cp.radius_meters, 5, 150)}
          </div>
        </div>

        <div class="card">
          <strong>4. Ses, Titresim ve Bitis Kosullari</strong>
          <div class="form-grid" style="margin-top:10px;">
            ${checkField("Yakalama Sesi", "audio_haptic.capture_sound_enabled", audio.capture_sound_enabled)}
            ${checkField("Haptik Titresim", "audio_haptic.haptic_feedback_enabled", audio.haptic_feedback_enabled)}
            ${checkField("Sistem Geneli Sessize Al", "audio_haptic.system_force_mute", audio.system_force_mute)}
            ${checkField("Sure Bitince Bitir", "end_conditions.end_on_time_expire", endc.end_on_time_expire)}
            ${checkField("Tum Kacaklar Yakalaninca", "end_conditions.end_on_all_hiders_caught", endc.end_on_all_hiders_caught)}
            ${checkField("Son Kacak Kazanir", "end_conditions.end_on_last_hider_wins", endc.end_on_last_hider_wins)}
            ${checkField("Oda Sahibi Bitirebilir", "end_conditions.allow_owner_finish", endc.allow_owner_finish)}
          </div>
        </div>

        <div class="card" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <label class="label" style="margin:0;">Aktif Oyuna Uygula (Opsiyonel):</label>
            <select class="select" id="cfg-active-game" style="width:auto;min-width:220px;">
              <option value="">Sadece yeni oyunlar icin kaydet</option>
              ${games.map((g) => `<option value="${esc(g.game_id)}">${esc(g.room_title)} (${esc(g.room_code)})</option>`).join("")}
            </select>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-ghost" type="button" id="cfg-revert">${icon("reset", 15)} Geri Al</button>
            <button class="btn btn-primary" type="submit" ${saving ? "disabled" : ""}>${icon("save", 15)} Degisiklikleri Kaydet</button>
          </div>
        </div>
      </form>

      <div class="card">
        <strong>Surum Gecmisi</strong>
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:10px;">
          ${versions
            .map(
              (v) => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:8px;background:var(--bg-elevated);border-radius:8px;">
              <span><strong>v${v.version}</strong> - ${esc(v.change_summary)}</span>
              <span style="font-size:12px;color:var(--text-secondary);">${new Date(v.created_at).toLocaleString("tr-TR")}</span>
            </div>
          `
            )
            .join("")}
        </div>
      </div>
    `;

    container.querySelectorAll<HTMLButtonElement>("[data-cfg]").forEach((b) => {
      b.addEventListener("click", () => selectProfile(Number(b.dataset.cfg)));
    });

    container.querySelectorAll<HTMLInputElement | HTMLSelectElement>("[data-path]").forEach((el) => {
      el.addEventListener("change", () => {
        const [grp, key] = el.dataset.path!.split(".");
        if (!draftSettings[grp]) draftSettings[grp] = {};
        if (el instanceof HTMLInputElement && el.type === "checkbox") {
          draftSettings[grp][key] = el.checked;
        } else if (el instanceof HTMLInputElement && el.type === "number") {
          draftSettings[grp][key] = Number(el.value);
        } else {
          draftSettings[grp][key] = el.value;
        }
      });
    });

    container.querySelector("#cfg-revert")?.addEventListener("click", () => {
      draftSettings = JSON.parse(JSON.stringify(originalSettings));
      render();
    });

    container.querySelector("#cfg-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const diffs = computeDiffSummary();
      const applyGameId = (container.querySelector("#cfg-active-game") as HTMLSelectElement).value || null;
      const summary = diffs.length > 0 ? diffs.join(" | ") : "Degisiklik yok (surum yenileme)";

      openConfirmModal({
        title: applyGameId ? "Aktif Oyuna Ayar Uygulama Onayi" : "Ayar Degisikliklerini Onayla",
        description: `${applyGameId ? "DIKKAT: Secili aktif oyunun kurallari canli olarak degistirilecektir! " : ""}Ozet: ${summary}`,
        requireReason: Boolean(applyGameId),
        danger: Boolean(applyGameId),
        confirmLabel: "Kaydet ve Surumu Artir",
        onConfirm: async (reason) => {
          saving = true;
          try {
            await adminApi.updateConfig(selectedId, {
              settings_json: draftSettings,
              change_summary: summary.slice(0, 280),
              apply_to_active_game_id: applyGameId,
              reason: reason || summary.slice(0, 280),
            });
            statusMsg = "Ayar profili guncellendi ve yeni surum kaydedildi.";
            const refreshed = await adminApi.getConfigs();
            configs.splice(0, configs.length, ...refreshed.configs);
            selectProfile(selectedId);
          } finally {
            saving = false;
          }
        },
      });
    });
  }

  render();
}

function numField(label: string, path: string, val: number, min: number, max: number): string {
  return `
    <div>
      <label class="label">${esc(label)} (${min}-${max})</label>
      <input class="input" type="number" min="${min}" max="${max}" step="any" data-path="${path}" value="${val ?? min}" />
    </div>
  `;
}

function checkField(label: string, path: string, checked: boolean): string {
  return `
    <label style="display:flex;align-items:center;gap:8px;padding-top:18px;cursor:pointer;">
      <input type="checkbox" data-path="${path}" ${checked ? "checked" : ""} />
      <span>${esc(label)}</span>
    </label>
  `;
}
