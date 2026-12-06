import L from "leaflet";
import type {
  ActiveCheckpointView,
  GameArea,
  PingView,
  PlayerLocationView,
  RoomPlayerView,
  SafeZoneView,
} from "../types/models";
import { renderCheckpointSvg, renderMarkerHtml } from "./markers";

export class GameMapController {
  private map: L.Map;
  private areaLayer = L.layerGroup();
  private safeZoneLayer = L.layerGroup();
  private checkpointLayer = L.layerGroup();
  private pingLayer = L.layerGroup();
  private playerMarkers = new Map<number, { marker: L.Marker; accuracyCircle: L.Circle; lastUpdated: number }>();
  private areaFitted = false;

  constructor(
    container: HTMLElement,
    tileUrl: string,
    attribution: string,
    onMapClick?: (lat: number, lng: number) => void
  ) {
    this.map = L.map(container, {
      zoomControl: false,
      attributionControl: true,
    }).setView([39.9035, 32.861], 15);

    L.tileLayer(tileUrl, {
      attribution,
      maxZoom: 19,
    }).addTo(this.map);

    this.areaLayer.addTo(this.map);
    this.safeZoneLayer.addTo(this.map);
    this.checkpointLayer.addTo(this.map);
    this.pingLayer.addTo(this.map);

    if (onMapClick) {
      this.map.on("click", (e: L.LeafletMouseEvent) => {
        onMapClick(e.latlng.lat, e.latlng.lng);
      });
    }
  }

  invalidateSize(): void {
    this.map.invalidateSize();
  }

  renderArea(area: GameArea | null): void {
    this.areaLayer.clearLayers();
    if (!area) return;

    let bounds: L.LatLngBounds | null = null;
    if (area.geometry_type === "POLYGON") {
      const coords = (area.geometry_json as { coordinates?: number[][][] }).coordinates?.[0] || [];
      const latlngs = coords.map(([lng, lat]) => [lat, lng] as [number, number]);
      if (latlngs.length >= 3) {
        const poly = L.polygon(latlngs, {
          color: "#38BDF8",
          weight: 2.5,
          fillColor: "#38BDF8",
          fillOpacity: 0.08,
        }).addTo(this.areaLayer);
        bounds = poly.getBounds();
      }
    } else if (area.geometry_type === "CIRCLE" && area.radius_meters) {
      const circle = L.circle([area.center_lat, area.center_lng], {
        radius: area.radius_meters,
        color: "#38BDF8",
        weight: 2.5,
        fillColor: "#38BDF8",
        fillOpacity: 0.08,
      }).addTo(this.areaLayer);
      bounds = circle.getBounds();
    }

    for (const ng of area.no_go_zones || []) {
      if (ng.geometry_type === "POLYGON") {
        const coords = (ng.geometry_json as { coordinates?: number[][][] }).coordinates?.[0] || [];
        const latlngs = coords.map(([lng, lat]) => [lat, lng] as [number, number]);
        if (latlngs.length >= 3) {
          L.polygon(latlngs, {
            color: "#EF4444",
            weight: 2,
            dashArray: "6 4",
            fillColor: "#EF4444",
            fillOpacity: 0.2,
          })
            .bindTooltip(`Yasak Bolge: ${ng.name}`)
            .addTo(this.areaLayer);
        }
      } else if (ng.radius_meters) {
        L.circle([ng.center_lat, ng.center_lng], {
          radius: ng.radius_meters,
          color: "#EF4444",
          weight: 2,
          dashArray: "6 4",
          fillColor: "#EF4444",
          fillOpacity: 0.2,
        })
          .bindTooltip(`Yasak Bolge: ${ng.name}`)
          .addTo(this.areaLayer);
      }
    }

    if (bounds && !this.areaFitted) {
      this.map.fitBounds(bounds, { padding: [36, 36] });
      this.areaFitted = true;
    } else if (!this.areaFitted) {
      this.map.setView([area.center_lat, area.center_lng], 15);
      this.areaFitted = true;
    }
  }

  renderSafeZone(sz: SafeZoneView | null): void {
    this.safeZoneLayer.clearLayers();
    if (!sz || !sz.enabled) return;

    L.circle([sz.center_lat, sz.center_lng], {
      radius: sz.current_radius_meters,
      color: "#10B981",
      weight: 2.5,
      dashArray: sz.is_shrinking_active ? undefined : "8 6",
      fillColor: "#10B981",
      fillOpacity: 0.06,
    }).addTo(this.safeZoneLayer);

    if (sz.next_radius_meters < sz.current_radius_meters) {
      L.circle([sz.center_lat, sz.center_lng], {
        radius: sz.next_radius_meters,
        color: "#F59E0B",
        weight: 1.5,
        dashArray: "4 6",
        fill: false,
      }).addTo(this.safeZoneLayer);
    }
  }

  renderCheckpoints(checkpoints: ActiveCheckpointView[]): void {
    this.checkpointLayer.clearLayers();
    for (const cp of checkpoints) {
      L.circle([cp.lat, cp.lng], {
        radius: cp.radius_meters,
        color: "#38BDF8",
        weight: 1.5,
        fillColor: "#38BDF8",
        fillOpacity: 0.14,
      }).addTo(this.checkpointLayer);

      const icon = L.divIcon({
        className: "zipe-marker-wrapper",
        html: renderCheckpointSvg(),
        iconSize: [30, 30],
        iconAnchor: [15, 15],
      });
      L.marker([cp.lat, cp.lng], { icon })
        .bindTooltip(`Checkpoint: ${cp.name}`)
        .addTo(this.checkpointLayer);
    }
  }

  renderPings(pings: PingView[]): void {
    this.pingLayer.clearLayers();
    const now = Date.now();
    for (const p of pings) {
      if (new Date(p.expires_at).getTime() <= now) continue;
      L.circle([p.lat, p.lng], {
        radius: p.radius_meters,
        color: "#F59E0B",
        weight: 2,
        dashArray: "5 5",
        fillColor: "#F59E0B",
        fillOpacity: 0.2,
      })
        .bindTooltip(p.message ? `Sinyal: ${p.message}` : "Oyuncu Sinyali")
        .addTo(this.pingLayer);
    }
  }

  renderPlayers(
    players: RoomPlayerView[],
    locations: PlayerLocationView[],
    selfUserId: number,
    staleThresholdSec: number,
    onSelectPlayer?: (player: RoomPlayerView) => void
  ): void {
    const locMap = new Map<number, PlayerLocationView>();
    for (const l of locations) locMap.set(l.user_id, l);

    const visibleIds = new Set<number>();
    const nowSec = Date.now() / 1000;

    for (const player of players) {
      const loc = locMap.get(player.user_id);
      if (!loc) continue;
      visibleIds.add(player.user_id);

      const isSelf = player.user_id === selfUserId;
      const isStale = nowSec - loc.received_at > staleThresholdSec;
      const icon = L.divIcon({
        className: "zipe-marker-wrapper",
        html: renderMarkerHtml(player, isSelf, isStale),
        iconSize: [0, 0],
      });

      const existing = this.playerMarkers.get(player.user_id);
      if (existing) {
        existing.marker.setLatLng([loc.lat, loc.lng]);
        existing.marker.setIcon(icon);
        existing.accuracyCircle.setLatLng([loc.lat, loc.lng]);
        existing.accuracyCircle.setRadius(Math.min(200, Math.max(4, loc.accuracy)));
        existing.lastUpdated = loc.received_at;
      } else {
        const accuracyCircle = L.circle([loc.lat, loc.lng], {
          radius: Math.min(200, Math.max(4, loc.accuracy)),
          color: isSelf ? "#38BDF8" : "#94A3B8",
          weight: 1,
          opacity: 0.35,
          fillOpacity: 0.08,
        }).addTo(this.map);

        const marker = L.marker([loc.lat, loc.lng], { icon }).addTo(this.map);
        if (onSelectPlayer) {
          marker.on("click", () => onSelectPlayer(player));
        }
        this.playerMarkers.set(player.user_id, {
          marker,
          accuracyCircle,
          lastUpdated: loc.received_at,
        });
      }
    }

    for (const [uid, entry] of this.playerMarkers.entries()) {
      if (!visibleIds.has(uid)) {
        entry.marker.remove();
        entry.accuracyCircle.remove();
        this.playerMarkers.delete(uid);
      }
    }
  }

  centerOn(lat: number, lng: number): void {
    this.map.setView([lat, lng], Math.max(this.map.getZoom(), 16), { animate: true });
  }

  destroy(): void {
    this.map.remove();
  }
}
