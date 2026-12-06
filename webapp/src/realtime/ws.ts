import { getApiBase } from "../api/client";

export type WsStatus = "DISCONNECTED" | "CONNECTING" | "CONNECTED" | "RECONNECTING";

export interface WsEnvelope {
  type: string;
  event_id?: string;
  room_id?: string;
  server_timestamp?: number;
  sequence?: number;
  data?: Record<string, any>;
}

export class RealtimeClient {
  private ws: WebSocket | null = null;
  private roomId: string | null = null;
  private token: string | null = null;
  private reconnectAttempt = 0;
  private reconnectTimer: number | null = null;
  private heartbeatTimer: number | null = null;
  private manualClose = false;
  private seenEvents = new Set<string>();
  public simulateLoss = false;

  private onEvent: (msg: WsEnvelope) => void;
  private onStatus: (status: WsStatus) => void;

  constructor(onEvent: (msg: WsEnvelope) => void, onStatus: (status: WsStatus) => void) {
    this.onEvent = onEvent;
    this.onStatus = onStatus;
  }

  connect(roomId: string, token: string): void {
    this.disconnect();
    this.roomId = roomId;
    this.token = token;
    this.manualClose = false;
    this.openSocket();
  }

  private openSocket(): void {
    if (!this.roomId || !this.token || this.manualClose) return;
    this.onStatus(this.reconnectAttempt > 0 ? "RECONNECTING" : "CONNECTING");

    const envWs = (import.meta.env.VITE_WS_BASE_URL as string | undefined) || "";
    let wsBase = envWs.replace(/\/+$/, "");
    if (!wsBase) {
      const apiBase = getApiBase();
      if (apiBase.startsWith("https://")) wsBase = apiBase.replace(/^https:/, "wss:");
      else if (apiBase.startsWith("http://")) wsBase = apiBase.replace(/^http:/, "ws:");
      else {
        const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
        wsBase = `${proto}//${window.location.host}`;
      }
    }
    const url = `${wsBase}/ws/rooms/${this.roomId}?token=${encodeURIComponent(this.token)}`;
    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      this.reconnectAttempt = 0;
      this.onStatus("CONNECTED");
      this.startHeartbeat();
    };

    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data) as WsEnvelope;
        if (msg.event_id) {
          if (this.seenEvents.has(msg.event_id)) return;
          this.seenEvents.add(msg.event_id);
          if (this.seenEvents.size > 500) {
            const first = this.seenEvents.values().next().value;
            if (first) this.seenEvents.delete(first);
          }
        }
        this.onEvent(msg);
      } catch {
        // Ignore malformed frame
      }
    };

    ws.onclose = () => {
      this.stopHeartbeat();
      if (this.manualClose) {
        this.onStatus("DISCONNECTED");
        return;
      }
      this.scheduleReconnect();
    };

    ws.onerror = () => {
      // onclose will trigger reconnect
    };
  }

  private scheduleReconnect(): void {
    this.onStatus("RECONNECTING");
    const delayMs = Math.min(15000, 1000 * Math.pow(1.6, this.reconnectAttempt));
    this.reconnectAttempt += 1;
    this.reconnectTimer = window.setTimeout(() => {
      this.openSocket();
    }, delayMs);
  }

  private startHeartbeat(): void {
    this.stopHeartbeat();
    this.heartbeatTimer = window.setInterval(() => {
      this.send({ type: "ping" });
    }, 15000);
  }

  private stopHeartbeat(): void {
    if (this.heartbeatTimer !== null) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  send(payload: Record<string, any>): boolean {
    if (this.simulateLoss) return false;
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return false;
    this.ws.send(JSON.stringify(payload));
    return true;
  }

  disconnect(): void {
    this.manualClose = true;
    this.stopHeartbeat();
    if (this.reconnectTimer !== null) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // ignore
      }
      this.ws = null;
    }
    this.onStatus("DISCONNECTED");
  }
}
