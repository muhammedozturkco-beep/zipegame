import type { ClientConfig, RoomSnapshot, ScreenName, UserSummary } from "../types/models";
import type { GpsPermissionState, GpsReading } from "../realtime/gps";
import type { WsStatus } from "../realtime/ws";

export interface AppState {
  screen: ScreenName;
  user: UserSummary | null;
  clientConfig: ClientConfig;
  recentRooms: Array<Record<string, any>>;
  snapshot: RoomSnapshot | null;
  wsStatus: WsStatus;
  gpsState: GpsPermissionState;
  wakeLockActive: boolean;
  lastGpsReading: GpsReading | null;
  gpsError: string | null;
  bannerAlert: { title: string; subtitle: string; key: string } | null;
  pendingRoomCode: string | null;
  pendingInviteToken: string | null;
  offline: boolean;
  authError: string | null;
}

type Listener = (state: AppState) => void;

class Store {
  private state: AppState = {
    screen: "AUTH",
    user: null,
    clientConfig: {
      debug_mode: false,
      map_tile_url: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
      map_tile_attribution: "OpenStreetMap contributors, CARTO",
    },
    recentRooms: [],
    snapshot: null,
    wsStatus: "DISCONNECTED",
    gpsState: "UNKNOWN",
    wakeLockActive: false,
    lastGpsReading: null,
    gpsError: null,
    bannerAlert: null,
    pendingRoomCode: null,
    pendingInviteToken: null,
    offline: !navigator.onLine,
    authError: null,
  };

  private listeners = new Set<Listener>();

  get(): AppState {
    return this.state;
  }

  set(partial: Partial<AppState>): void {
    this.state = { ...this.state, ...partial };
    for (const l of this.listeners) {
      l(this.state);
    }
  }

  subscribe(fn: Listener): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }
}

export const store = new Store();
