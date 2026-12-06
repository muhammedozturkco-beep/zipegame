import { adminApi } from "../api/adminApi";
import { openConfirmModal } from "../components/ConfirmModal";
import { AreaMapEditor } from "../map-editor/AreaEditor";
import { esc, icon } from "../utils/icons";

export async function renderMapAreasScreen(
  container: HTMLElement,
  tileUrl: string,
  tileAttr: string
): Promise<() => void> {
  let areas: any[] = [];
  let selectedArea: any | null = null;
  let editor: AreaMapEditor | null = null;
  let statusMsg = "";
  let errorMsg = "";
  const visibleLayers: Record<string, boolean> = {
    PLAY_ZONE: true,
    NO_GO_ZONE: true,
    SAFE_ZONE: true,
    CHECKPOINT: true,
    SPAWN_POINT: true,
  };

  async function refresh(): Promise<void> {
    const res = await adminApi.getAreas();
    areas = res.areas;
    render();
  }

  function render(): void {
    const playZones = areas.filter((a) => a.area_type === "PLAY_ZONE");

    container.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;">
        <h2 style="margin:0;font-size:18px;">Harita ve Oyun Alanlari Editoru</h2>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" id="ae-new">${icon("plus", 14)} Yeni Alan Ciz</button>
          <button class="btn btn-ghost btn-sm" id="ae-undo">Kose Geri Al</button>
          <button class="btn btn-ghost btn-sm" id="ae-clear">Cizimi Temizle</button>
        </div>
      </div>

      ${statusMsg ? `<div class="card" style="border-color:rgba(16,185,129,0.5);color:#6EE7B7;">${esc(statusMsg)}</div>` : ""}
      ${errorMsg ? `<div class="card" style="border-color:rgba(239,68,68,0.5);color:#FCA5A5;">${esc(errorMsg)}</div>` : ""}

      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        <span class="label" style="margin:0;">Katmanlar:</span>
        ${Object.keys(visibleLayers)
          .map(
            (k) => `
          <button class="btn btn-sm ${visibleLayers[k] ? "btn-primary" : "btn-ghost"}" data-layer="${k}">
            ${icon("layers", 13)} ${k}
          </button>
        `
          )
          .join("")}
      </div>

      <div class="split-grid">
        <div class="card" style="padding:10px;">
          <div style="font-size:12px;color:var(--text-secondary);margin-bottom:8px;">
            Haritaya tiklayarak poligon kose noktalari ekleyin veya daire merkezi secin. Kose noktalarini surukleyerek duzenleyebilirsiniz.
          </div>
          <div id="admin-area-map" class="map-box"></div>
        </div>

        <div class="card" style="display:flex;flex-direction:column;gap:12px;">
          <strong>${selectedArea ? `Duzenle: ${esc(selectedArea.name)}` : "Yeni Alan Ozellikleri"}</strong>
          <form id="ae-form" style="display:flex;flex-direction:column;gap:10px;">
            <div>
              <label class="label">Alan Adi</label>
              <input class="input" id="ae-name" value="${esc(selectedArea?.name || "")}" required minlength="2" />
            </div>
            <div>
              <label class="label">Aciklama</label>
              <input class="input" id="ae-desc" value="${esc(selectedArea?.description || "")}" />
            </div>
            <div class="form-grid">
              <div>
                <label class="label">Alan Turu</label>
                <select class="select" id="ae-type" ${selectedArea ? "disabled" : ""}>
                  <option value="PLAY_ZONE" ${selectedArea?.area_type === "PLAY_ZONE" ? "selected" : ""}>Oyun Alani (PLAY_ZONE)</option>
                  <option value="NO_GO_ZONE" ${selectedArea?.area_type === "NO_GO_ZONE" ? "selected" : ""}>Yasak Bolge (NO_GO_ZONE)</option>
                  <option value="CHECKPOINT" ${selectedArea?.area_type === "CHECKPOINT" ? "selected" : ""}>Checkpoint</option>
                  <option value="SPAWN_POINT" ${selectedArea?.area_type === "SPAWN_POINT" ? "selected" : ""}>Baslangic Noktasi</option>
                </select>
              </div>
              <div>
                <label class="label">Geometri</label>
                <select class="select" id="ae-geom">
                  <option value="POLYGON" ${(!selectedArea || selectedArea.geometry_type === "POLYGON") ? "selected" : ""}>Poligon</option>
                  <option value="CIRCLE" ${selectedArea?.geometry_type === "CIRCLE" ? "selected" : ""}>Daire</option>
                </select>
              </div>
            </div>
            <div class="form-grid">
              <div>
                <label class="label">Ust Oyun Alani (Alt bolgeler icin)</label>
                <select class="select" id="ae-parent">
                  <option value="">Yok (Ana Alan)</option>
                  ${playZones
                    .map(
                      (pz) => `<option value="${pz.id}" ${selectedArea?.parent_area_id === pz.id ? "selected" : ""}>${esc(pz.name)}</option>`
                    )
                    .join("")}
                </select>
              </div>
              <div>
                <label class="label">Yaricap (metre - Daire ise)</label>
                <input class="input" id="ae-radius" type="number" min="5" max="20000" value="${selectedArea?.radius_meters || 250}" />
              </div>
            </div>
            <div class="form-grid">
              <div>
                <label class="label">Min Oyuncu</label>
                <input class="input" id="ae-minp" type="number" min="2" max="200" value="${selectedArea?.min_players || 2}" />
              </div>
              <div>
                <label class="label">Max Oyuncu</label>
                <input class="input" id="ae-maxp" type="number" min="2" max="500" value="${selectedArea?.max_players || 40}" />
              </div>
            </div>
            <div class="form-grid">
              <div>
                <label class="label">Kullanim Baslangic (HH:MM)</label>
                <input class="input" id="ae-from" placeholder="08:00" value="${esc(selectedArea?.active_from_time || "")}" />
              </div>
              <div>
                <label class="label">Kullanim Bitis (HH:MM)</label>
                <input class="input" id="ae-to" placeholder="23:00" value="${esc(selectedArea?.active_to_time || "")}" />
              </div>
            </div>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
              <input type="checkbox" id="ae-active" ${selectedArea ? (selectedArea.is_active ? "checked" : "") : "checked"} />
              <span>Alan Aktif</span>
            </label>
            <div id="ae-draft-info" style="font-size:12px;color:var(--text-secondary);"></div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="btn btn-primary" type="submit">${icon("save", 15)} Kaydet</button>
              ${
                selectedArea
                  ? `<button class="btn btn-danger" type="button" id="ae-delete">${icon("trash", 15)} Sil</button>`
                  : ""
              }
            </div>
          </form>
        </div>
      </div>

      <div class="card">
        <strong>Kayitli Alanlar (${areas.length})</strong>
        <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;">
          ${areas
            .map(
              (a) => `
            <button class="btn btn-sm ${selectedArea?.id === a.id ? "btn-primary" : "btn-ghost"}" data-pick-area="${a.id}">
              ${esc(a.name)} (${esc(a.area_type)}) ${a.is_active ? "" : "[Pasif]"}
            </button>
          `
            )
            .join("")}
        </div>
      </div>
    `;

    const mapEl = container.querySelector("#admin-area-map") as HTMLElement;
    editor?.destroy();
    editor = new AreaMapEditor(
      mapEl,
      tileUrl,
      tileAttr,
      (draft) => {
        const info = container.querySelector("#ae-draft-info");
        if (info) {
          info.textContent =
            draft.geometryType === "POLYGON"
              ? `Poligon kose sayisi: ${draft.vertices.length}`
              : draft.circleCenter
                ? `Daire merkezi secildi (yaricap: ${draft.circleRadius} m)`
                : "Daire merkezi icin haritaya tiklayin.";
        }
      },
      (picked) => {
        selectedArea = picked;
        render();
      }
    );

    const geomSel = container.querySelector("#ae-geom") as HTMLSelectElement;
    const radInput = container.querySelector("#ae-radius") as HTMLInputElement;
    editor.setMode(geomSel.value as "POLYGON" | "CIRCLE", Number(radInput.value) || 250);
    editor.loadExistingAreas(areas, visibleLayers);
    if (selectedArea) {
      editor.loadDraftFromArea(selectedArea);
    }

    geomSel.addEventListener("change", () => {
      editor?.setMode(geomSel.value as "POLYGON" | "CIRCLE", Number(radInput.value) || 250);
    });
    radInput.addEventListener("input", () => {
      editor?.setRadius(Number(radInput.value) || 50);
    });

    container.querySelector("#ae-new")?.addEventListener("click", () => {
      selectedArea = null;
      statusMsg = "";
      errorMsg = "";
      render();
    });
    container.querySelector("#ae-undo")?.addEventListener("click", () => editor?.undoVertex());
    container.querySelector("#ae-clear")?.addEventListener("click", () => editor?.clearDraft());

    container.querySelectorAll<HTMLButtonElement>("[data-layer]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.dataset.layer!;
        visibleLayers[k] = !visibleLayers[k];
        render();
      });
    });

    container.querySelectorAll<HTMLButtonElement>("[data-pick-area]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.dataset.pickArea);
        selectedArea = areas.find((a) => a.id === id) || null;
        render();
      });
    });

    container.querySelector("#ae-delete")?.addEventListener("click", () => {
      if (!selectedArea) return;
      openConfirmModal({
        title: "Alani Sil",
        description: `"${selectedArea.name}" alani kalici olarak silinecektir.`,
        requireReason: true,
        danger: true,
        confirmLabel: "Alani Sil",
        onConfirm: async (reason) => {
          await adminApi.deleteArea(selectedArea.id, reason);
          selectedArea = null;
          statusMsg = "Alan silindi.";
          await refresh();
        },
      });
    });

    container.querySelector("#ae-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      errorMsg = "";
      statusMsg = "";
      const geo = editor?.buildGeoPayload();
      if (!geo) {
        errorMsg = "Lutfen harita uzerinde gecerli bir poligon (en az 3 kose) veya daire belirleyin.";
        render();
        return;
      }
      const parentVal = (container.querySelector("#ae-parent") as HTMLSelectElement).value;
      const fromVal = (container.querySelector("#ae-from") as HTMLInputElement).value.trim();
      const toVal = (container.querySelector("#ae-to") as HTMLInputElement).value.trim();
      const payload = {
        name: (container.querySelector("#ae-name") as HTMLInputElement).value.trim(),
        description: (container.querySelector("#ae-desc") as HTMLInputElement).value.trim(),
        area_type: (container.querySelector("#ae-type") as HTMLSelectElement).value,
        geometry_type: geomSel.value,
        parent_area_id: parentVal ? Number(parentVal) : null,
        ...geo,
        is_active: (container.querySelector("#ae-active") as HTMLInputElement).checked,
        min_players: Number((container.querySelector("#ae-minp") as HTMLInputElement).value),
        max_players: Number((container.querySelector("#ae-maxp") as HTMLInputElement).value),
        active_from_time: fromVal || null,
        active_to_time: toVal || null,
      };
      try {
        if (selectedArea) {
          await adminApi.updateArea(selectedArea.id, payload);
          statusMsg = "Alan basariyla guncellendi.";
        } else {
          await adminApi.createArea(payload);
          statusMsg = "Yeni oyun alani olusturuldu.";
        }
        selectedArea = null;
        await refresh();
      } catch (err) {
        errorMsg = err instanceof Error ? err.message : "Alan kaydedilemedi";
        render();
      }
    });
  }

  await refresh();
  return () => editor?.destroy();
}
