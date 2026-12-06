import L from "leaflet";

export interface DraftAreaGeometry {
  geometryType: "POLYGON" | "CIRCLE";
  vertices: Array<[number, number]>; // [lat, lng]
  circleCenter: [number, number] | null;
  circleRadius: number;
}

export class AreaMapEditor {
  private map: L.Map;
  private existingLayer = L.layerGroup();
  private draftLayer = L.layerGroup();
  private vertexMarkers: L.Marker[] = [];
  public draft: DraftAreaGeometry = {
    geometryType: "POLYGON",
    vertices: [],
    circleCenter: null,
    circleRadius: 250,
  };
  private onDraftChange: (d: DraftAreaGeometry) => void;
  private onSelectArea?: (area: any) => void;

  constructor(
    container: HTMLElement,
    tileUrl: string,
    attribution: string,
    onDraftChange: (d: DraftAreaGeometry) => void,
    onSelectArea?: (area: any) => void
  ) {
    this.onDraftChange = onDraftChange;
    this.onSelectArea = onSelectArea;
    this.map = L.map(container).setView([39.9035, 32.861], 14);
    L.tileLayer(tileUrl, { attribution, maxZoom: 19 }).addTo(this.map);
    this.existingLayer.addTo(this.map);
    this.draftLayer.addTo(this.map);

    this.map.on("click", (e: L.LeafletMouseEvent) => {
      if (this.draft.geometryType === "POLYGON") {
        this.draft.vertices.push([e.latlng.lat, e.latlng.lng]);
      } else {
        this.draft.circleCenter = [e.latlng.lat, e.latlng.lng];
      }
      this.renderDraft();
      this.onDraftChange(this.draft);
    });
  }

  setMode(geometryType: "POLYGON" | "CIRCLE", radius = 250): void {
    this.draft.geometryType = geometryType;
    this.draft.circleRadius = radius;
    this.renderDraft();
  }

  setRadius(radius: number): void {
    this.draft.circleRadius = radius;
    this.renderDraft();
  }

  loadExistingAreas(areas: any[], visibleLayers: Record<string, boolean>): void {
    this.existingLayer.clearLayers();
    const colorMap: Record<string, string> = {
      PLAY_ZONE: "#38BDF8",
      NO_GO_ZONE: "#EF4444",
      SAFE_ZONE: "#10B981",
      CHECKPOINT: "#F59E0B",
      SPAWN_POINT: "#A855F7",
    };

    for (const a of areas) {
      if (visibleLayers[a.area_type] === false) continue;
      const color = colorMap[a.area_type] || "#38BDF8";
      let layer: L.Layer | null = null;
      if (a.geometry_type === "POLYGON") {
        const ring = a.geometry_json?.coordinates?.[0] || [];
        const latlngs = ring.map(([lng, lat]: number[]) => [lat, lng] as [number, number]);
        if (latlngs.length >= 3) {
          layer = L.polygon(latlngs, { color, weight: 2, fillOpacity: a.is_active ? 0.14 : 0.04 });
        }
      } else {
        layer = L.circle([a.center_lat, a.center_lng], {
          radius: a.radius_meters || 25,
          color,
          weight: 2,
          fillOpacity: a.is_active ? 0.2 : 0.05,
        });
      }
      if (layer) {
        layer.bindTooltip(`${a.name} (${a.area_type})`);
        layer.on("click", (ev: L.LeafletEvent) => {
          L.DomEvent.stopPropagation(ev);
          this.onSelectArea?.(a);
        });
        layer.addTo(this.existingLayer);
      }
    }
  }

  loadDraftFromArea(area: any): void {
    if (area.geometry_type === "POLYGON") {
      const ring = area.geometry_json?.coordinates?.[0] || [];
      const verts = ring.slice(0, ring.length > 1 && ring[0][0] === ring[ring.length - 1][0] ? -1 : undefined);
      this.draft = {
        geometryType: "POLYGON",
        vertices: verts.map(([lng, lat]: number[]) => [lat, lng] as [number, number]),
        circleCenter: null,
        circleRadius: 250,
      };
    } else {
      this.draft = {
        geometryType: "CIRCLE",
        vertices: [],
        circleCenter: [area.center_lat, area.center_lng],
        circleRadius: area.radius_meters || 50,
      };
    }
    this.map.setView([area.center_lat, area.center_lng], 15);
    this.renderDraft();
    this.onDraftChange(this.draft);
  }

  undoVertex(): void {
    this.draft.vertices.pop();
    this.renderDraft();
    this.onDraftChange(this.draft);
  }

  clearDraft(): void {
    this.draft.vertices = [];
    this.draft.circleCenter = null;
    this.renderDraft();
    this.onDraftChange(this.draft);
  }

  renderDraft(): void {
    this.draftLayer.clearLayers();
    this.vertexMarkers = [];

    if (this.draft.geometryType === "POLYGON") {
      if (this.draft.vertices.length >= 2) {
        L.polygon(this.draft.vertices, {
          color: "#F59E0B",
          weight: 2.5,
          dashArray: "6 4",
          fillOpacity: 0.16,
        }).addTo(this.draftLayer);
      }
      this.draft.vertices.forEach(([lat, lng], idx) => {
        const m = L.marker([lat, lng], {
          draggable: true,
          icon: L.divIcon({
            className: "",
            html: `<div style="width:14px;height:14px;border-radius:50%;background:#F59E0B;border:2px solid #070A0F;transform:translate(-7px,-7px);"></div>`,
            iconSize: [0, 0],
          }),
        }).addTo(this.draftLayer);

        m.on("drag", () => {
          const p = m.getLatLng();
          this.draft.vertices[idx] = [p.lat, p.lng];
          this.onDraftChange(this.draft);
        });
        m.on("dragend", () => this.renderDraft());
        this.vertexMarkers.push(m);
      });
    } else if (this.draft.circleCenter) {
      L.circle(this.draft.circleCenter, {
        radius: this.draft.circleRadius,
        color: "#F59E0B",
        weight: 2.5,
        dashArray: "6 4",
        fillOpacity: 0.16,
      }).addTo(this.draftLayer);
    }
  }

  buildGeoPayload(): { geometry_json: Record<string, any>; center_lat: number; center_lng: number; radius_meters: number | null } | null {
    if (this.draft.geometryType === "POLYGON") {
      if (this.draft.vertices.length < 3) return null;
      const ring = this.draft.vertices.map(([lat, lng]) => [lng, lat]);
      ring.push(ring[0]);
      const avgLat = this.draft.vertices.reduce((s, v) => s + v[0], 0) / this.draft.vertices.length;
      const avgLng = this.draft.vertices.reduce((s, v) => s + v[1], 0) / this.draft.vertices.length;
      return {
        geometry_json: { type: "Polygon", coordinates: [ring] },
        center_lat: Number(avgLat.toFixed(6)),
        center_lng: Number(avgLng.toFixed(6)),
        radius_meters: null,
      };
    }
    if (!this.draft.circleCenter) return null;
    const [lat, lng] = this.draft.circleCenter;
    return {
      geometry_json: { type: "Circle", center: [lng, lat], radius: this.draft.circleRadius },
      center_lat: Number(lat.toFixed(6)),
      center_lng: Number(lng.toFixed(6)),
      radius_meters: this.draft.circleRadius,
    };
  }

  invalidate(): void {
    this.map.invalidateSize();
  }

  destroy(): void {
    this.map.remove();
  }
}
