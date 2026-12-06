export type GpsPermissionState = "UNKNOWN" | "ACTIVE" | "DENIED" | "UNAVAILABLE" | "MOCK";

export interface GpsReading {
  lat: number;
  lng: number;
  accuracy: number;
  heading: number | null;
  speed: number | null;
  timestamp: number;
  isMock: boolean;
}

export class GpsAndWakeLockManager {
  private watchId: number | null = null;
  private wakeLock: WakeLockSentinel | null = null;
  private mockTimer: number | null = null;
  private mockReading: GpsReading | null = null;
  private onReading: (r: GpsReading) => void;
  private onStatus: (state: GpsPermissionState, wakeActive: boolean, error?: string) => void;
  public wakeLockActive = false;
  public state: GpsPermissionState = "UNKNOWN";

  constructor(
    onReading: (r: GpsReading) => void,
    onStatus: (state: GpsPermissionState, wakeActive: boolean, error?: string) => void
  ) {
    this.onReading = onReading;
    this.onStatus = onStatus;
    document.addEventListener("visibilitychange", this.handleVisibility);
  }

  private handleVisibility = () => {
    if (document.visibilityState === "visible" && this.state === "ACTIVE") {
      void this.acquireWakeLock();
    }
  };

  async acquireWakeLock(): Promise<void> {
    if (!("wakeLock" in navigator)) {
      this.wakeLockActive = false;
      this.onStatus(this.state, false);
      return;
    }
    try {
      this.wakeLock = await navigator.wakeLock.request("screen");
      this.wakeLockActive = true;
      this.wakeLock.addEventListener("release", () => {
        this.wakeLockActive = false;
        this.onStatus(this.state, false);
      });
      this.onStatus(this.state, true);
    } catch {
      this.wakeLockActive = false;
      this.onStatus(this.state, false);
    }
  }

  async startLiveGps(): Promise<boolean> {
    this.stopMockGps();
    if (!("geolocation" in navigator)) {
      this.state = "UNAVAILABLE";
      this.onStatus("UNAVAILABLE", false, "Tarayici konum ozelligini desteklemiyor.");
      return false;
    }

    return new Promise((resolve) => {
      let resolved = false;
      this.watchId = navigator.geolocation.watchPosition(
        (pos) => {
          this.state = "ACTIVE";
          if (!resolved) {
            resolved = true;
            void this.acquireWakeLock();
            resolve(true);
          }
          this.onStatus("ACTIVE", this.wakeLockActive);
          this.onReading({
            lat: pos.coords.latitude,
            lng: pos.coords.longitude,
            accuracy: pos.coords.accuracy,
            heading: pos.coords.heading,
            speed: pos.coords.speed,
            timestamp: pos.timestamp || Date.now(),
            isMock: false,
          });
        },
        (err) => {
          if (err.code === err.PERMISSION_DENIED) {
            this.state = "DENIED";
            this.onStatus("DENIED", false, "Konum izni reddedildi.");
            this.stop();
          } else {
            this.onStatus("UNAVAILABLE", this.wakeLockActive, err.message);
          }
          if (!resolved) {
            resolved = true;
            resolve(false);
          }
        },
        {
          enableHighAccuracy: true,
          maximumAge: 4000,
          timeout: 12000,
        }
      );
    });
  }

  startMockGps(initialLat: number, initialLng: number, accuracy = 8): void {
    this.stopLiveGps();
    this.state = "MOCK";
    this.mockReading = {
      lat: initialLat,
      lng: initialLng,
      accuracy,
      heading: 0,
      speed: 1.4,
      timestamp: Date.now(),
      isMock: true,
    };
    this.onStatus("MOCK", this.wakeLockActive);
    this.onReading(this.mockReading);
    this.mockTimer = window.setInterval(() => {
      if (this.mockReading && this.state === "MOCK") {
        this.mockReading = { ...this.mockReading, timestamp: Date.now() };
        this.onReading(this.mockReading);
      }
    }, 3000);
  }

  setMockPosition(lat: number, lng: number, accuracy?: number): void {
    if (!this.mockReading) {
      this.startMockGps(lat, lng, accuracy ?? 8);
      return;
    }
    this.mockReading = {
      ...this.mockReading,
      lat,
      lng,
      accuracy: accuracy ?? this.mockReading.accuracy,
      timestamp: Date.now(),
    };
    this.onReading(this.mockReading);
  }

  stopLiveGps(): void {
    if (this.watchId !== null && "geolocation" in navigator) {
      navigator.geolocation.clearWatch(this.watchId);
      this.watchId = null;
    }
  }

  stopMockGps(): void {
    if (this.mockTimer !== null) {
      clearInterval(this.mockTimer);
      this.mockTimer = null;
    }
  }

  stop(): void {
    this.stopLiveGps();
    this.stopMockGps();
    if (this.wakeLock) {
      void this.wakeLock.release().catch(() => {});
      this.wakeLock = null;
    }
    this.wakeLockActive = false;
    this.state = "UNKNOWN";
    this.onStatus("UNKNOWN", false);
  }

  destroy(): void {
    this.stop();
    document.removeEventListener("visibilitychange", this.handleVisibility);
  }
}
