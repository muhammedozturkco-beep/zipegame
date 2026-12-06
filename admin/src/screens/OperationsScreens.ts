import { adminApi, getAdminApiBase } from "../api/adminApi";
import { openConfirmModal } from "../components/ConfirmModal";
import { esc, icon } from "../utils/icons";

export async function renderUsersScreen(container: HTMLElement): Promise<void> {
  let query = "";
  async function load(): Promise<void> {
    const { users } = await adminApi.getUsers(query);
    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <h2 style="margin:0;font-size:18px;">Oyuncular ve Moderasyon</h2>
        <form id="usr-search-form" style="display:flex;gap:6px;">
          <input class="input" id="usr-q" value="${esc(query)}" placeholder="Ad veya kullanici adi ara..." style="width:220px;" />
          <button class="btn btn-primary btn-sm" type="submit">${icon("search", 14)} Ara</button>
        </form>
      </div>

      <div class="card desktop-table table-wrap">
        <table>
          <thead>
            <tr><th>ID</th><th>Ad</th><th>Telegram ID</th><th>Rol</th><th>Durum</th><th>Risk / Uyari</th><th>Islemler</th></tr>
          </thead>
          <tbody>
            ${users
              .map(
                (u) => `
              <tr>
                <td>#${u.id}</td>
                <td><strong>${esc(u.display_name)}</strong><br><span style="font-size:11px;color:var(--text-secondary);">@${esc(u.username || "-")}</span></td>
                <td style="font-family:var(--font-mono);">${u.telegram_id ?? "-"}</td>
                <td><span class="pill">${esc(u.system_role)}</span></td>
                <td><span class="pill ${u.status === "ACTIVE" ? "pill-ok" : "pill-danger"}">${esc(u.status)}</span></td>
                <td>Risk: ${u.risk_score} / Uyari: ${u.warning_count}</td>
                <td>
                  <div style="display:flex;gap:4px;flex-wrap:wrap;">
                    <button class="btn btn-ghost btn-sm" data-mod="WARN:${u.id}">Uyar</button>
                    <button class="btn btn-ghost btn-sm" data-mod="SUSPEND:${u.id}">Askiya Al</button>
                    ${
                      u.status === "BANNED" || u.status === "SUSPENDED"
                        ? `<button class="btn btn-success btn-sm" data-mod="UNBAN:${u.id}">Engel Kaldir</button>`
                        : `<button class="btn btn-danger btn-sm" data-mod="BAN:${u.id}">Engelle</button>`
                    }
                    <button class="btn btn-ghost btn-sm" data-kvkk-export="${u.id}" title="KVKK Disari Aktar">${icon("download", 13)}</button>
                    <button class="btn btn-danger btn-sm" data-kvkk-del="${u.id}" title="KVKK Anonimlestir">${icon("trash", 13)}</button>
                  </div>
                </td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>

      <div class="mobile-cards" style="display:flex;flex-direction:column;gap:8px;">
        ${users
          .map(
            (u) => `
          <div class="card">
            <div style="display:flex;justify-content:space-between;">
              <strong>${esc(u.display_name)}</strong>
              <span class="pill">${esc(u.status)}</span>
            </div>
            <div style="font-size:12px;color:var(--text-secondary);margin:4px 0;">Risk: ${u.risk_score} | Uyari: ${u.warning_count}</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;">
              <button class="btn btn-ghost btn-sm" data-mod="WARN:${u.id}">Uyar</button>
              <button class="btn btn-danger btn-sm" data-mod="BAN:${u.id}">Engelle</button>
            </div>
          </div>
        `
          )
          .join("")}
      </div>
    `;

    container.querySelector("#usr-search-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      query = (container.querySelector("#usr-q") as HTMLInputElement).value;
      void load();
    });

    container.querySelectorAll<HTMLButtonElement>("[data-mod]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [action, uidStr] = btn.dataset.mod!.split(":");
        openConfirmModal({
          title: `Kullanici Moderasyonu (${action})`,
          description: `#${uidStr} numarali kullaniciya ${action} islemi uygulanacaktir.`,
          requireReason: true,
          danger: action === "BAN" || action === "SUSPEND",
          onConfirm: async (reason) => {
            await adminApi.moderateUser(Number(uidStr), action, reason, action === "SUSPEND" ? 24 : undefined);
            await load();
          },
        });
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-kvkk-export]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const data = await adminApi.exportUserData(Number(btn.dataset.kvkkExport));
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `zipe-user-${btn.dataset.kvkkExport}.json`;
        a.click();
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-kvkk-del]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openConfirmModal({
          title: "KVKK Veri Anonimlestirme",
          description: "Kullanicinin kisisel verileri kalici olarak anonimlestirilecektir.",
          requireReason: true,
          danger: true,
          onConfirm: async (reason) => {
            await adminApi.anonymizeUser(Number(btn.dataset.kvkkDel), reason);
            await load();
          },
        });
      });
    });
  }
  await load();
}

export async function renderRoomsScreen(container: HTMLElement): Promise<void> {
  async function load(): Promise<void> {
    const { rooms } = await adminApi.getRooms();
    container.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h2 style="margin:0;font-size:18px;">Odalar ve Davetler</h2>
        <button class="btn btn-ghost btn-sm" id="rm-ref">${icon("refresh", 14)} Yenile</button>
      </div>
      <div class="card table-wrap">
        <table>
          <thead><tr><th>Kod</th><th>Oda Adi</th><th>Alan</th><th>Mod</th><th>Oyuncu</th><th>Durum</th><th>Islem</th></tr></thead>
          <tbody>
            ${rooms
              .map(
                (r) => `
              <tr>
                <td style="font-family:var(--font-mono);">${esc(r.code)}</td>
                <td>${esc(r.title)}</td>
                <td>${esc(r.area_name)}</td>
                <td>${esc(r.game_mode)}</td>
                <td>${r.player_count}/${r.max_players}</td>
                <td><span class="pill">${esc(r.status)}</span></td>
                <td>
                  ${
                    !["FINISHED", "CANCELLED", "ABORTED"].includes(r.status)
                      ? `<button class="btn btn-danger btn-sm" data-close-room="${esc(r.id)}">Odayi Kapat</button>`
                      : "-"
                  }
                </td>
              </tr>
            `
              )
              .join("") || `<tr><td colspan="7" style="text-align:center;">Oda bulunamadi.</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
    container.querySelector("#rm-ref")?.addEventListener("click", () => void load());
    container.querySelectorAll<HTMLButtonElement>("[data-close-room]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openConfirmModal({
          title: "Odayi Kapat",
          description: "Oda iptal edilecek ve tum canli konumlar silinecektir.",
          requireReason: true,
          danger: true,
          onConfirm: async (reason) => {
            await adminApi.closeRoom(btn.dataset.closeRoom!, reason);
            await load();
          },
        });
      });
    });
  }
  await load();
}

export async function renderNotificationsScreen(container: HTMLElement): Promise<void> {
  const { templates } = await adminApi.getNotifications();
  container.innerHTML = `
    <h2 style="margin:0;font-size:18px;">Bildirim Sablonlari ve Grup Duyurulari</h2>
    <div style="display:flex;flex-direction:column;gap:12px;">
      ${templates
        .map(
          (t) => `
        <form class="card" data-tpl-id="${t.id}" style="display:flex;flex-direction:column;gap:8px;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong>${esc(t.key)} (${esc(t.channel)})</strong>
            <label style="display:flex;align-items:center;gap:6px;">
              <input type="checkbox" class="tpl-enabled" ${t.is_enabled ? "checked" : ""} /> Aktif
            </label>
          </div>
          <input class="input tpl-title" value="${esc(t.title)}" />
          <textarea class="textarea tpl-body" rows="2">${esc(t.body_template)}</textarea>
          <div style="display:flex;justify-content:flex-end;">
            <button class="btn btn-primary btn-sm" type="submit">${icon("save", 14)} Kaydet</button>
          </div>
        </form>
      `
        )
        .join("")}
    </div>
  `;
  container.querySelectorAll<HTMLFormElement>("[data-tpl-id]").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = Number(form.dataset.tplId);
      const title = (form.querySelector(".tpl-title") as HTMLInputElement).value;
      const body = (form.querySelector(".tpl-body") as HTMLTextAreaElement).value;
      const enabled = (form.querySelector(".tpl-enabled") as HTMLInputElement).checked;
      await adminApi.updateNotification(id, title, body, enabled);
      await renderNotificationsScreen(container);
    });
  });
}

export async function renderAnalyticsScreen(container: HTMLElement): Promise<void> {
  const data = await adminApi.getAnalytics();
  container.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
      <h2 style="margin:0;font-size:18px;">Analitik ve Raporlar</h2>
      <a class="btn btn-primary btn-sm" href="${getAdminApiBase()}/api/admin/analytics/export.csv" target="_blank" id="csv-dl">
        ${icon("download", 14)} CSV Disari Aktar
      </a>
    </div>
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Orneklenen Oyun</div><div class="kpi-value">${data.total_games_sampled}</div></div>
      <div class="card"><div class="kpi-label">Mod Dagilimi</div><pre style="margin:8px 0 0;font-size:12px;">${esc(JSON.stringify(data.by_mode, null, 2))}</pre></div>
      <div class="card"><div class="kpi-label">Durum Dagilimi</div><pre style="margin:8px 0 0;font-size:12px;">${esc(JSON.stringify(data.by_status, null, 2))}</pre></div>
      <div class="card"><div class="kpi-label">Bitis Nedenleri</div><pre style="margin:8px 0 0;font-size:12px;">${esc(JSON.stringify(data.by_finish_reason, null, 2))}</pre></div>
    </div>
    <div class="card">
      <strong>Olay Dagilimi</strong>
      <pre style="margin:8px 0 0;font-size:12px;overflow-x:auto;">${esc(JSON.stringify(data.event_breakdown, null, 2))}</pre>
    </div>
  `;
}

export async function renderSecurityScreen(container: HTMLElement): Promise<void> {
  const sec = await adminApi.getSecurity();
  container.innerHTML = `
    <h2 style="margin:0;font-size:18px;">Guvenlik, Hile Riski ve Sikayetler</h2>
    <div class="split-grid">
      <div class="card">
        <strong>Yuksek Riskli Oyuncular</strong>
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:10px;">
          ${sec.risk_users
            .map(
              (u) => `
            <div style="display:flex;justify-content:space-between;padding:8px;background:var(--bg-elevated);border-radius:8px;">
              <span>${esc(u.display_name)} (#${u.id})</span>
              <span class="pill pill-warn">Risk: ${u.risk_score}</span>
            </div>
          `
            )
            .join("") || `<div style="color:var(--text-secondary);">Risk sinyali olan oyuncu yok.</div>`}
        </div>
      </div>
      <div class="card">
        <strong>Sikayetler (${sec.reports.length})</strong>
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:10px;">
          ${sec.reports
            .map(
              (r) => `
            <div style="padding:10px;background:var(--bg-elevated);border-radius:8px;">
              <div style="display:flex;justify-content:space-between;">
                <strong>${esc(r.category)} (#${r.target_user_id})</strong>
                <span class="pill">${esc(r.status)}</span>
              </div>
              <p style="margin:6px 0;font-size:12px;color:var(--text-secondary);">${esc(r.description)}</p>
              ${
                r.status === "OPEN"
                  ? `<button class="btn btn-primary btn-sm" data-resolve="${r.id}">Incelendi Olarak Kapat</button>`
                  : ""
              }
            </div>
          `
            )
            .join("") || `<div style="color:var(--text-secondary);">Acik sikayet kaydi yok.</div>`}
        </div>
      </div>
    </div>
  `;
  container.querySelectorAll<HTMLButtonElement>("[data-resolve]").forEach((btn) => {
    btn.addEventListener("click", () => {
      openConfirmModal({
        title: "Sikayeti Kapat",
        description: "Inceleme notunu kaydederek sikayet kaydini kapatin.",
        requireReason: true,
        onConfirm: async (reason) => {
          await adminApi.resolveReport(Number(btn.dataset.resolve), reason);
          await renderSecurityScreen(container);
        },
      });
    });
  });
}

export async function renderHealthScreen(container: HTMLElement): Promise<void> {
  const h = await adminApi.getHealth();
  container.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 style="margin:0;font-size:18px;">Sistem Sagligi ve Performans</h2>
      <button class="btn btn-ghost btn-sm" id="hl-ref">${icon("refresh", 14)} Olc</button>
    </div>
    <div class="kpi-grid">
      <div class="card"><div class="kpi-label">Durum</div><div class="kpi-value" style="color:var(--accent-success);">${esc(h.status)}</div></div>
      <div class="card"><div class="kpi-label">Ortam</div><div class="kpi-value">${esc(h.environment)}</div></div>
      <div class="card"><div class="kpi-label">Veritabani Gecikmesi</div><div class="kpi-value">${h.db_latency_ms} ms</div></div>
      <div class="card"><div class="kpi-label">Ephemeral Store / Redis</div><div class="kpi-value">${h.ephemeral_store_latency_ms} ms</div></div>
      <div class="card"><div class="kpi-label">Aktif WebSocket</div><div class="kpi-value">${h.ws_connections}</div></div>
      <div class="card"><div class="kpi-label">Surec RAM Kullanimi</div><div class="kpi-value">${h.process_memory_mb} MB</div></div>
      <div class="card"><div class="kpi-label">CPU Kullanimi</div><div class="kpi-value">%${h.cpu_percent}</div></div>
      <div class="card"><div class="kpi-label">Mock GPS Durumu</div><div class="kpi-value">${h.mock_gps_allowed ? "DEV ACIK" : "KAPALI"}</div></div>
    </div>
  `;
  container.querySelector("#hl-ref")?.addEventListener("click", () => void renderHealthScreen(container));
}

export async function renderOperatorsScreen(container: HTMLElement): Promise<void> {
  const { operators } = await adminApi.getOperators();
  container.innerHTML = `
    <h2 style="margin:0;font-size:18px;">Yonetici Hesaplari ve RBAC Yetkileri</h2>
    <div class="split-grid">
      <div class="card table-wrap">
        <table>
          <thead><tr><th>Kullanici Adi</th><th>Gorunen Ad</th><th>Rol</th><th>Durum</th></tr></thead>
          <tbody>
            ${operators
              .map(
                (o) => `
              <tr>
                <td>${esc(o.admin_username || "-")}</td>
                <td>${esc(o.display_name)}</td>
                <td>
                  <select class="select" data-op-role="${o.id}" style="min-width:130px;">
                    ${["SUPER_ADMIN", "ADMIN", "MODERATOR", "SUPPORT"]
                      .map((r) => `<option value="${r}" ${o.system_role === r ? "selected" : ""}>${r}</option>`)
                      .join("")}
                  </select>
                </td>
                <td><span class="pill pill-ok">${esc(o.status)}</span></td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
      <div class="card">
        <strong>Yeni Yonetici Olustur</strong>
        <form id="op-create-form" style="display:flex;flex-direction:column;gap:10px;margin-top:10px;">
          <div><label class="label">Kullanici Adi</label><input class="input" id="op-uname" required minlength="3" /></div>
          <div><label class="label">Gorunen Ad</label><input class="input" id="op-dname" required minlength="2" /></div>
          <div><label class="label">Parola (min 8 karakter)</label><input class="input" id="op-pass" type="password" required minlength="8" /></div>
          <div>
            <label class="label">Rol</label>
            <select class="select" id="op-role">
              <option value="MODERATOR">MODERATOR</option>
              <option value="ADMIN">ADMIN</option>
              <option value="SUPPORT">SUPPORT</option>
              <option value="SUPER_ADMIN">SUPER_ADMIN</option>
            </select>
          </div>
          <button class="btn btn-primary" type="submit">${icon("plus", 14)} Yonetici Ekle</button>
        </form>
      </div>
    </div>
  `;
  container.querySelectorAll<HTMLSelectElement>("[data-op-role]").forEach((sel) => {
    sel.addEventListener("change", () => {
      openConfirmModal({
        title: "Yetki Rolu Degisikligi",
        description: `Yonetici #${sel.dataset.opRole} yeni rolu: ${sel.value}`,
        requireReason: true,
        danger: true,
        onConfirm: async (reason) => {
          await adminApi.updateOperatorRole(Number(sel.dataset.opRole), sel.value, reason);
          await renderOperatorsScreen(container);
        },
      });
    });
  });
  container.querySelector("#op-create-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    await adminApi.createOperator({
      admin_username: (container.querySelector("#op-uname") as HTMLInputElement).value.trim(),
      display_name: (container.querySelector("#op-dname") as HTMLInputElement).value.trim(),
      password: (container.querySelector("#op-pass") as HTMLInputElement).value,
      system_role: (container.querySelector("#op-role") as HTMLSelectElement).value,
    });
    await renderOperatorsScreen(container);
  });
}

export async function renderSettingsScreen(container: HTMLElement): Promise<void> {
  const { settings } = await adminApi.getSettings();
  container.innerHTML = `
    <h2 style="margin:0;font-size:18px;">Genel Sistem Ayarlari ve Gizlilik Politikasi</h2>
    <div style="display:flex;flex-direction:column;gap:12px;">
      ${settings
        .map(
          (s) => `
        <form class="card" data-set-key="${esc(s.key)}" style="display:flex;flex-direction:column;gap:8px;">
          <strong>${esc(s.key)}</strong>
          <div style="font-size:12px;color:var(--text-secondary);">${esc(s.description)}</div>
          <textarea class="textarea set-json" rows="4" style="font-family:var(--font-mono);">${esc(JSON.stringify(s.value_json, null, 2))}</textarea>
          <div style="display:flex;justify-content:flex-end;">
            <button class="btn btn-primary btn-sm" type="submit">${icon("save", 14)} Kaydet</button>
          </div>
        </form>
      `
        )
        .join("")}
    </div>
  `;
  container.querySelectorAll<HTMLFormElement>("[data-set-key]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const key = form.dataset.setKey!;
      const raw = (form.querySelector(".set-json") as HTMLTextAreaElement).value;
      const parsed = JSON.parse(raw);
      openConfirmModal({
        title: `Sistem Ayarini Guncelle (${key})`,
        description: "Bu degisiklik tum sistem davranisini etkileyebilir.",
        danger: true,
        onConfirm: async () => {
          await adminApi.updateSetting(key, parsed);
          await renderSettingsScreen(container);
        },
      });
    });
  });
}

export async function renderAuditLogsScreen(container: HTMLElement): Promise<void> {
  const { logs } = await adminApi.getAuditLogs(150);
  container.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 style="margin:0;font-size:18px;">Denetim Kayitlari</h2>
      <button class="btn btn-ghost btn-sm" id="aud-ref">${icon("refresh", 14)} Yenile</button>
    </div>
    <div class="card table-wrap">
      <table>
        <thead><tr><th>Zaman</th><th>Yonetici</th><th>Islem</th><th>Kaynak</th><th>Neden</th></tr></thead>
        <tbody>
          ${logs
            .map(
              (l) => `
            <tr>
              <td style="font-size:12px;white-space:nowrap;">${new Date(l.created_at).toLocaleString("tr-TR")}</td>
              <td>${esc(l.admin_name)}</td>
              <td><span class="pill">${esc(l.action)}</span></td>
              <td style="font-family:var(--font-mono);font-size:12px;">${esc(l.resource_type)}:${esc(l.resource_id)}</td>
              <td>${esc(l.reason || "-")}</td>
            </tr>
          `
            )
            .join("")}
        </tbody>
      </table>
    </div>
  `;
  container.querySelector("#aud-ref")?.addEventListener("click", () => void renderAuditLogsScreen(container));
}
