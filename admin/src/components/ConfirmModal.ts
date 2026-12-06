import { esc, icon } from "../utils/icons";

export function openConfirmModal(options: {
  title: string;
  description: string;
  requireReason?: boolean;
  danger?: boolean;
  confirmLabel?: string;
  onConfirm: (reason: string) => Promise<void> | void;
}): void {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay";
  overlay.innerHTML = `
    <div class="modal-card">
      <div style="display:flex;align-items:center;justify-content:space-between;">
        <div style="display:flex;align-items:center;gap:8px;color:${options.danger ? "var(--accent-danger)" : "var(--accent-warning)"};">
          ${icon("alert", 18)}
          <strong>${esc(options.title)}</strong>
        </div>
        <button class="btn btn-ghost btn-sm" id="cm-close">${icon("close", 15)}</button>
      </div>
      <p style="margin:0;color:var(--text-secondary);font-size:13px;">${esc(options.description)}</p>
      ${
        options.requireReason
          ? `<div>
               <label class="label" for="cm-reason">Islem Nedeni (Denetim kaydina yazilir)</label>
               <textarea class="textarea" id="cm-reason" rows="2" placeholder="En az 3 karakter aciklama girin..."></textarea>
             </div>`
          : ""
      }
      <div id="cm-error" style="color:#FCA5A5;font-size:12px;"></div>
      <div style="display:flex;justify-content:flex-end;gap:8px;">
        <button class="btn btn-ghost" id="cm-cancel">Vazgec</button>
        <button class="btn ${options.danger ? "btn-danger" : "btn-primary"}" id="cm-ok">
          ${icon("check", 15)} ${esc(options.confirmLabel || "Onayla")}
        </button>
      </div>
    </div>
  `;

  const close = () => overlay.remove();
  overlay.querySelector("#cm-close")?.addEventListener("click", close);
  overlay.querySelector("#cm-cancel")?.addEventListener("click", close);
  overlay.querySelector("#cm-ok")?.addEventListener("click", async () => {
    const reasonEl = overlay.querySelector("#cm-reason") as HTMLTextAreaElement | null;
    const reason = reasonEl?.value.trim() || "";
    if (options.requireReason && reason.length < 3) {
      const err = overlay.querySelector("#cm-error");
      if (err) err.textContent = "Lutfen gecerli bir islem nedeni girin.";
      return;
    }
    const okBtn = overlay.querySelector("#cm-ok") as HTMLButtonElement;
    okBtn.disabled = true;
    try {
      await options.onConfirm(reason);
      close();
    } catch (e) {
      const err = overlay.querySelector("#cm-error");
      if (err) err.textContent = e instanceof Error ? e.message : "Islem basarisiz";
      okBtn.disabled = false;
    }
  });

  document.body.appendChild(overlay);
}
