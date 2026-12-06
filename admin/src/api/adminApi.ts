const ADMIN_TOKEN_KEY = "zipe_admin_token";

export function getAdminApiBase(): string {
  const envBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
  return (localStorage.getItem("zipe_api_base") || envBase).replace(/\/+$/, "");
}

export class AdminApiClient {
  private token: string | null = localStorage.getItem(ADMIN_TOKEN_KEY);

  setToken(token: string | null): void {
    this.token = token;
    if (token) localStorage.setItem(ADMIN_TOKEN_KEY, token);
    else localStorage.removeItem(ADMIN_TOKEN_KEY);
  }

  getToken(): string | null {
    return this.token;
  }

  async request<T = any>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...((init.headers as Record<string, string>) || {}),
    };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;

    const res = await fetch(`${getAdminApiBase()}${path}`, { ...init, headers });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const errBody = await res.json();
        msg = errBody.detail || msg;
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    return (await res.json()) as T;
  }

  login(username: string, password: string) {
    return this.request<{ access_token: string; user: any }>("/api/auth/admin/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  }

  getMe() {
    return this.request<{ user: any; client_config: any }>("/api/me");
  }

  getDashboard() {
    return this.request<{ metrics: Record<string, number> }>("/api/admin/dashboard");
  }

  getGames(activeOnly = false) {
    return this.request<{ games: any[] }>(`/api/admin/games?active_only=${activeOnly}`);
  }

  getGameSnapshot(gameId: string, exactCoords = false) {
    return this.request<any>(`/api/admin/games/${gameId}/snapshot?exact_coords=${exactCoords}`);
  }

  pauseGame(gameId: string, reason: string) {
    return this.request(`/api/admin/games/${gameId}/pause`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  resumeGame(gameId: string, reason: string) {
    return this.request(`/api/admin/games/${gameId}/resume`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  finishGame(gameId: string, reason: string) {
    return this.request(`/api/admin/games/${gameId}/finish`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  spectatePlayer(roomId: string, userId: number, reason: string) {
    return this.request(`/api/admin/rooms/${roomId}/players/${userId}/spectate`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  kickPlayer(roomId: string, userId: number, reason: string) {
    return this.request(`/api/admin/rooms/${roomId}/players/${userId}/kick`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  setRoomNote(roomId: string, note: string) {
    return this.request(`/api/admin/rooms/${roomId}/note?note=${encodeURIComponent(note)}`, {
      method: "POST",
    });
  }

  getAreas() {
    return this.request<{ areas: any[] }>("/api/admin/areas");
  }

  createArea(payload: Record<string, any>) {
    return this.request("/api/admin/areas", { method: "POST", body: JSON.stringify(payload) });
  }

  updateArea(id: number, payload: Record<string, any>) {
    return this.request(`/api/admin/areas/${id}`, { method: "PUT", body: JSON.stringify(payload) });
  }

  deleteArea(id: number, reason: string) {
    return this.request(`/api/admin/areas/${id}?reason=${encodeURIComponent(reason)}`, { method: "DELETE" });
  }

  getConfigs() {
    return this.request<{ configs: any[] }>("/api/admin/game-configs");
  }

  getConfigVersions(id: number) {
    return this.request<{ versions: any[] }>(`/api/admin/game-configs/${id}/versions`);
  }

  updateConfig(id: number, payload: Record<string, any>) {
    return this.request(`/api/admin/game-configs/${id}`, { method: "PUT", body: JSON.stringify(payload) });
  }

  getUsers(q = "") {
    return this.request<{ users: any[] }>(`/api/admin/users?q=${encodeURIComponent(q)}`);
  }

  moderateUser(userId: number, action: string, reason: string, durationHours?: number) {
    return this.request(`/api/admin/users/${userId}/moderate`, {
      method: "POST",
      body: JSON.stringify({ action, reason, duration_hours: durationHours || null }),
    });
  }

  exportUserData(userId: number) {
    return this.request(`/api/admin/users/${userId}/export`);
  }

  anonymizeUser(userId: number, reason: string) {
    return this.request(`/api/admin/users/${userId}/anonymize`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  getRooms() {
    return this.request<{ rooms: any[] }>("/api/admin/rooms");
  }

  closeRoom(roomId: string, reason: string) {
    return this.request(`/api/admin/rooms/${roomId}/close`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  getNotifications() {
    return this.request<{ templates: any[] }>("/api/admin/notifications");
  }

  updateNotification(id: number, title: string, bodyTemplate: string, isEnabled: boolean) {
    const p = new URLSearchParams({ title, body_template: bodyTemplate, is_enabled: String(isEnabled) });
    return this.request(`/api/admin/notifications/${id}?${p.toString()}`, { method: "PUT" });
  }

  getAnalytics() {
    return this.request<any>("/api/admin/analytics");
  }

  getSecurity() {
    return this.request<{ reports: any[]; risk_users: any[]; data_requests: any[] }>("/api/admin/security");
  }

  resolveReport(id: number, note: string) {
    return this.request(`/api/admin/security/reports/${id}/resolve?resolution_note=${encodeURIComponent(note)}`, {
      method: "POST",
    });
  }

  getHealth() {
    return this.request<any>("/api/admin/health");
  }

  getOperators() {
    return this.request<{ operators: any[] }>("/api/admin/operators");
  }

  createOperator(payload: Record<string, any>) {
    return this.request("/api/admin/operators", { method: "POST", body: JSON.stringify(payload) });
  }

  updateOperatorRole(userId: number, systemRole: string, reason: string) {
    return this.request(`/api/admin/operators/${userId}/role`, {
      method: "PUT",
      body: JSON.stringify({ system_role: systemRole, reason }),
    });
  }

  getSettings() {
    return this.request<{ settings: any[] }>("/api/admin/settings");
  }

  updateSetting(key: string, valueJson: Record<string, any>) {
    return this.request(`/api/admin/settings/${key}`, {
      method: "PUT",
      body: JSON.stringify(valueJson),
    });
  }

  getAuditLogs(limit = 100) {
    return this.request<{ logs: any[] }>(`/api/admin/audit-logs?limit=${limit}`);
  }
}

export const adminApi = new AdminApiClient();
