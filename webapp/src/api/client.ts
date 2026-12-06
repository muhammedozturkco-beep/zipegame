import type { ClientConfig, GameArea, GameConfigProfile, RoomSnapshot, UserSummary } from "../types/models";

const TOKEN_KEY = "zipe_player_token";

export function getApiBase(): string {
  const envBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
  return (localStorage.getItem("zipe_api_base") || envBase).replace(/\/+$/, "");
}

export class ApiClient {
  private token: string | null = localStorage.getItem(TOKEN_KEY);

  setToken(token: string | null): void {
    this.token = token;
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  }

  getToken(): string | null {
    return this.token;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...((init.headers as Record<string, string>) || {}),
    };
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }

    const res = await fetch(`${getApiBase()}${path}`, { ...init, headers });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        msg = body.detail || msg;
      } catch {
        // ignore json parse failure
      }
      throw new Error(msg);
    }
    return (await res.json()) as T;
  }

  authTelegram(initData: string) {
    return this.request<{ access_token: string; user: UserSummary }>("/api/auth/telegram", {
      method: "POST",
      body: JSON.stringify({ init_data: initData }),
    });
  }

  devLogin(telegramId: number, displayName: string) {
    return this.request<{ access_token: string; user: UserSummary }>("/api/auth/dev-login", {
      method: "POST",
      body: JSON.stringify({ telegram_id: telegramId, display_name: displayName }),
    });
  }

  getMe() {
    return this.request<{
      user: UserSummary;
      recent_rooms: Array<Record<string, any>>;
      client_config: ClientConfig;
    }>("/api/me");
  }

  acceptPrivacy() {
    return this.request<{ accepted: boolean; privacy_accepted_at: string }>("/api/me/privacy", {
      method: "POST",
    });
  }

  requestDataExport(type: "EXPORT" | "DELETE") {
    return this.request<{ id: number; status: string }>(`/api/me/data-request?request_type=${type}`, {
      method: "POST",
    });
  }

  getAreas() {
    return this.request<{ areas: GameArea[] }>("/api/areas");
  }

  getConfigs() {
    return this.request<{ configs: GameConfigProfile[] }>("/api/configs");
  }

  createRoom(payload: {
    title: string;
    area_id: number;
    config_id: number;
    game_mode: string;
    initial_lat?: number;
    initial_lng?: number;
  }) {
    return this.request<RoomSnapshot>("/api/rooms", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  joinByCode(code: string, inviteToken?: string | null) {
    return this.request<RoomSnapshot>(`/api/rooms/code/${encodeURIComponent(code)}/join`, {
      method: "POST",
      body: JSON.stringify({ invite_token: inviteToken || null }),
    });
  }

  getRoom(roomId: string) {
    return this.request<RoomSnapshot>(`/api/rooms/${roomId}`);
  }

  setReady(roomId: string, ready: boolean) {
    return this.request(`/api/rooms/${roomId}/ready`, {
      method: "POST",
      body: JSON.stringify({ ready }),
    });
  }

  selectTeam(roomId: string, team: "HUNTERS" | "HIDERS" | "NONE") {
    return this.request(`/api/rooms/${roomId}/team`, {
      method: "POST",
      body: JSON.stringify({ team }),
    });
  }

  leaveRoom(roomId: string) {
    return this.request(`/api/rooms/${roomId}/leave`, { method: "POST" });
  }

  startGame(roomId: string) {
    return this.request(`/api/rooms/${roomId}/start`, { method: "POST" });
  }

  pauseGame(gameId: string) {
    return this.request(`/api/games/${gameId}/pause`, { method: "POST" });
  }

  resumeGame(gameId: string) {
    return this.request(`/api/games/${gameId}/resume`, { method: "POST" });
  }

  finishGame(gameId: string) {
    return this.request(`/api/games/${gameId}/finish`, { method: "POST" });
  }

  submitReport(targetUserId: number, category: string, description: string, roomId?: string) {
    const params = new URLSearchParams({
      target_user_id: String(targetUserId),
      category,
      description,
      ...(roomId ? { room_id: roomId } : {}),
    });
    return this.request(`/api/reports?${params.toString()}`, { method: "POST" });
  }
}

export const api = new ApiClient();
