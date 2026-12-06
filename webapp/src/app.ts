import "./styles/app.css";
import { api } from "./api/client";
import { tr } from "./i18n/tr";
import { GpsAndWakeLockManager } from "./realtime/gps";
import { RealtimeClient, type WsEnvelope } from "./realtime/ws";
import { renderAuthScreen } from "./screens/AuthScreen";
import { renderGameScreen } from "./screens/GameScreen";
import { renderHomeScreen } from "./screens/HomeScreen";
import { renderLobbyScreen } from "./screens/LobbyScreen";
import { renderPermissionScreen } from "./screens/PermissionScreen";
import { renderResultsScreen } from "./screens/ResultsScreen";
import { store } from "./state/store";
import type { RoomSnapshot } from "./types/models";
import { playTone } from "./utils/sound";
import { getTelegramInitData, initTelegramWebApp, parseDeepLinkParams, triggerHaptic } from "./utils/telegram";

const rootEl = document.getElementById("app") as HTMLElement;
let activeCleanup: (() => void) | null = null;
let currentScreenRendered: string | null = null;

const gpsManager = new GpsAndWakeLockManager(
  (reading) => {
    store.set({ lastGpsReading: reading });
    const st = store.get();
    if (st.snapshot && st.wsStatus === "CONNECTED") {
      wsClient.send({
        type: reading.isMock ? "location:mock_update" : "location:update",
        lat: reading.lat,
        lng: reading.lng,
        accuracy: reading.accuracy,
        heading: reading.heading,
        speed: reading.speed,
        client_timestamp: reading.timestamp,
      });
    }
  },
  (gpsState, wakeLockActive, err) => {
    store.set({ gpsState, wakeLockActive, gpsError: err || null });
  }
);

const wsClient = new RealtimeClient(
  (msg: WsEnvelope) => {
    handleWsEvent(msg);
  },
  (wsStatus) => {
    store.set({ wsStatus });
    // Resync room snapshot on reconnect
    const snap = store.get().snapshot;
    if (wsStatus === "CONNECTED" && snap) {
      void api
        .getRoom(snap.room.id)
        .then((fresh) => store.set({ snapshot: fresh }))
        .catch(() => {});
    }
  }
);

function handleWsEvent(msg: WsEnvelope): void {
  const st = store.get();
  if (msg.type === "room:state" && msg.data) {
    store.set({ snapshot: msg.data as unknown as RoomSnapshot });
    return;
  }

  const snap = st.snapshot;
  if (!snap || !msg.data) return;

  if (msg.type === "player:location") {
    const loc = msg.data as any;
    const others = snap.locations.filter((l) => l.user_id !== loc.user_id);
    store.set({ snapshot: { ...snap, locations: [...others, loc] } });
    return;
  }

  if (msg.type === "game:caught") {
    triggerHaptic("warning");
    playTone("catch");
    const alertKey = msg.event_id || String(Date.now());
    store.set({
      bannerAlert: {
        key: alertKey,
        title: `Yakalama! Kalan kacak: ${msg.data.remaining_hiders ?? "?"}`,
        subtitle: `Mesafe: ${msg.data.distance_meters ?? "?"} m`,
      },
    });
    setTimeout(() => {
      if (store.get().bannerAlert?.key === alertKey) {
        store.set({ bannerAlert: null });
      }
    }, 5000);
    void refreshRoomSnapshot(snap.room.id);
    return;
  }

  if (msg.type === "game:ping") {
    playTone("ping");
    const pings = [...snap.pings, msg.data as any];
    store.set({ snapshot: { ...snap, pings } });
    return;
  }

  if (msg.type === "game:safe_zone_updated") {
    store.set({
      snapshot: {
        ...snap,
        game: { ...snap.game, safe_zone: msg.data as any },
      },
    });
    return;
  }

  if (msg.type === "game:checkpoint_updated") {
    store.set({
      snapshot: {
        ...snap,
        game: { ...snap.game, active_checkpoints: msg.data.checkpoints || [] },
      },
    });
    return;
  }

  if (
    ["game:countdown", "game:hiding_started", "game:started", "game:paused", "game:resumed", "game:finished"].includes(
      msg.type
    )
  ) {
    playTone("phase");
    triggerHaptic("impact");
    void refreshRoomSnapshot(snap.room.id);
    return;
  }

  if (msg.type === "system:warning" || msg.type === "system:error") {
    playTone("alert");
    const key = msg.event_id || String(Date.now());
    store.set({
      bannerAlert: {
        key,
        title: String(msg.data.message || "Sistem uyarisi"),
        subtitle: String(msg.data.code || ""),
      },
    });
    setTimeout(() => {
      if (store.get().bannerAlert?.key === key) {
        store.set({ bannerAlert: null });
      }
    }, 4500);
    return;
  }

  // Refresh snapshot for player:joined, player:left, player:ready_changed, chat:message, etc.
  void refreshRoomSnapshot(snap.room.id);
}

async function refreshRoomSnapshot(roomId: string): Promise<void> {
  try {
    const fresh = await api.getRoom(roomId);
    store.set({ snapshot: fresh });
  } catch {
    // ignore transient error
  }
}

function enterRoom(snapshot: RoomSnapshot): void {
  store.set({ snapshot });
  const token = api.getToken();
  if (token) {
    wsClient.connect(snapshot.room.id, token);
  }
  if (snapshot.room.status === "LOBBY") {
    store.set({ screen: "LOBBY" });
  } else if (["FINISHED", "CANCELLED", "ABORTED"].includes(snapshot.room.status)) {
    store.set({ screen: "RESULTS" });
  } else {
    store.set({ screen: "PERMISSION" });
  }
}

function leaveRoomAndReturnHome(): void {
  wsClient.disconnect();
  gpsManager.stop();
  store.set({ snapshot: null, screen: "HOME", bannerAlert: null });
  void loadProfileAndGoHome();
}

async function loadProfileAndGoHome(): Promise<void> {
  try {
    const me = await api.getMe();
    store.set({
      user: me.user,
      recentRooms: me.recent_rooms,
      clientConfig: me.client_config,
      authError: null,
    });

    const { pendingRoomCode, pendingInviteToken } = store.get();
    if (pendingRoomCode) {
      store.set({ pendingRoomCode: null, pendingInviteToken: null });
      try {
        const snap = await api.joinByCode(pendingRoomCode, pendingInviteToken);
        enterRoom(snap);
        return;
      } catch {
        // Fallback to home if invite invalid
      }
    }
    store.set({ screen: "HOME" });
  } catch (err) {
    api.setToken(null);
    store.set({
      screen: "AUTH",
      authError: err instanceof Error ? err.message : tr.auth.failedDesc,
    });
  }
}

async function bootstrap(): Promise<void> {
  initTelegramWebApp();
  const deepLink = parseDeepLinkParams();
  store.set({ pendingRoomCode: deepLink.roomCode, pendingInviteToken: deepLink.inviteToken });

  window.addEventListener("online", () => store.set({ offline: false }));
  window.addEventListener("offline", () => store.set({ offline: true }));

  const initData = getTelegramInitData();
  if (initData) {
    try {
      const res = await api.authTelegram(initData);
      api.setToken(res.access_token);
      await loadProfileAndGoHome();
      return;
    } catch (err) {
      store.set({ authError: err instanceof Error ? err.message : tr.auth.failedDesc, screen: "AUTH" });
      return;
    }
  }

  if (api.getToken()) {
    await loadProfileAndGoHome();
    return;
  }

  store.set({
    screen: "AUTH",
    authError: "Telegram Mini App oturumu algilanmadi.",
  });
}

function renderRouter(): void {
  const st = store.get();
  if (currentScreenRendered === st.screen) return;
  currentScreenRendered = st.screen;
  activeCleanup?.();
  activeCleanup = null;

  if (st.screen === "AUTH") {
    renderAuthScreen(rootEl, () => void loadProfileAndGoHome());
  } else if (st.screen === "HOME") {
    renderHomeScreen(rootEl, enterRoom, () => {
      api.setToken(null);
      store.set({ user: null, screen: "AUTH", authError: "Oturum kapatildi." });
    });
  } else if (st.screen === "LOBBY") {
    activeCleanup = renderLobbyScreen(
      rootEl,
      () => store.set({ screen: "PERMISSION" }),
      () => leaveRoomAndReturnHome()
    );
  } else if (st.screen === "PERMISSION") {
    renderPermissionScreen(
      rootEl,
      async () => {
        const ok = await gpsManager.startLiveGps();
        if (ok) store.set({ screen: "GAME" });
        return ok;
      },
      () => {
        const snap = store.get().snapshot;
        const lat = snap?.area?.center_lat ?? 39.9035;
        const lng = snap?.area?.center_lng ?? 32.861;
        gpsManager.startMockGps(lat, lng, 8);
        store.set({ screen: "GAME" });
      },
      () => leaveRoomAndReturnHome()
    );
  } else if (st.screen === "GAME") {
    activeCleanup = renderGameScreen(rootEl, {
      ws: wsClient,
      gps: gpsManager,
      onExitToResults: () => {
        gpsManager.stop();
        wsClient.disconnect();
        store.set({ screen: "RESULTS" });
      },
      onLeaveRoom: () => {
        const snap = store.get().snapshot;
        if (snap) void api.leaveRoom(snap.room.id).catch(() => {});
        leaveRoomAndReturnHome();
      },
    });
  } else if (st.screen === "RESULTS") {
    renderResultsScreen(
      rootEl,
      () => leaveRoomAndReturnHome(),
      () => leaveRoomAndReturnHome()
    );
  }
}

store.subscribe(() => {
  // Re-render Auth screen if authError updates while already on AUTH
  if (store.get().screen === "AUTH" && currentScreenRendered === "AUTH") {
    renderAuthScreen(rootEl, () => void loadProfileAndGoHome());
    return;
  }
  renderRouter();
});

renderRouter();
void bootstrap();
