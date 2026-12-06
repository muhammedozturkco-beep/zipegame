export type SystemRole = "SUPER_ADMIN" | "ADMIN" | "MODERATOR" | "SUPPORT" | "PLAYER";
export type GameMode = "SOLO" | "TEAM" | "INFECTION";
export type GameStatus =
  | "CREATED"
  | "LOBBY"
  | "COUNTDOWN"
  | "HIDING"
  | "ACTIVE"
  | "PAUSED"
  | "FINISHED"
  | "CANCELLED"
  | "ABORTED";

export type PlayerRole = "SEEKER" | "HIDER" | "SPECTATOR";
export type TeamType = "NONE" | "HUNTERS" | "HIDERS";
export type PlayerStatus =
  | "WAITING"
  | "READY"
  | "ACTIVE"
  | "CAUGHT"
  | "ELIMINATED"
  | "SPECTATING"
  | "LEFT"
  | "KICKED";

export interface UserSummary {
  id: number;
  telegram_id: number | null;
  username: string | null;
  display_name: string;
  system_role: SystemRole;
  status: string;
  risk_score: number;
  warning_count: number;
  privacy_accepted_at: string | null;
  created_at: string;
  last_seen_at: string;
}

export interface ClientConfig {
  debug_mode: boolean;
  map_tile_url: string;
  map_tile_attribution: string;
}

export interface GameArea {
  id: number;
  name: string;
  description: string;
  area_type: string;
  geometry_type: "POLYGON" | "CIRCLE" | "POINT";
  geometry_json: Record<string, unknown>;
  center_lat: number;
  center_lng: number;
  radius_meters: number | null;
  is_active: boolean;
  allowed_modes: GameMode[];
  min_players: number;
  max_players: number;
  no_go_zones?: Array<{
    id: number;
    name: string;
    geometry_type: string;
    geometry_json: Record<string, unknown>;
    center_lat: number;
    center_lng: number;
    radius_meters: number | null;
  }>;
  spawn_points?: Array<{
    id: number;
    name: string;
    center_lat: number;
    center_lng: number;
  }>;
}

export interface GameConfigProfile {
  id: number;
  name: string;
  slug: string;
  description: string;
  version: number;
  is_default: boolean;
  settings_json: Record<string, any>;
  locked_fields_json: string[];
}

export interface RoomPlayerView {
  user_id: number;
  display_name: string;
  username: string | null;
  role: PlayerRole;
  team: TeamType;
  player_status: PlayerStatus;
  marker_variant: string;
  is_connected: boolean;
  joined_at: string;
  ready_at: string | null;
  caught_at: string | null;
  catches_count: number;
  checkpoints_reached: number;
  last_seen_at: string;
}

export interface PlayerLocationView {
  user_id: number;
  lat: number;
  lng: number;
  accuracy: number;
  heading: number | null;
  speed: number | null;
  received_at: number; // unix seconds
  approximate: boolean;
}

export interface SafeZoneView {
  enabled: boolean;
  is_shrinking_active: boolean;
  center_lat: number;
  center_lng: number;
  current_radius_meters: number;
  next_radius_meters: number;
  final_radius_meters: number;
  next_shrink_at: string | null;
}

export interface ActiveCheckpointView {
  id: number;
  name: string;
  lat: number;
  lng: number;
  radius_meters: number;
  reward_effect: string;
  expires_at: string;
}

export interface PingView {
  ping_id: string;
  user_id: number;
  lat: number;
  lng: number;
  radius_meters: number;
  exact: boolean;
  message: string;
  expires_at: string;
}

export interface GameEventView {
  event_id: string;
  event_type: string;
  actor_user_id: number | null;
  target_user_id: number | null;
  payload: Record<string, any>;
  created_at: string;
}

export interface RoomSnapshot {
  room: {
    id: string;
    code: string;
    title: string;
    owner_user_id: number;
    area_id: number;
    config_id: number;
    game_mode: GameMode;
    status: GameStatus;
    invite_token: string;
    max_players: number;
    created_at: string;
    expires_at: string;
  };
  area: GameArea | null;
  game: {
    id: string | null;
    status: GameStatus;
    game_mode: GameMode;
    config_version?: number;
    config_snapshot: Record<string, any>;
    phase_started_at?: string;
    phase_ends_at?: string | null;
    started_at?: string;
    finished_at?: string | null;
    winner_team?: TeamType | null;
    winner_user_id?: number | null;
    finish_reason?: string | null;
    safe_zone: SafeZoneView | null;
    active_checkpoints: ActiveCheckpointView[];
  };
  players: RoomPlayerView[];
  locations: PlayerLocationView[];
  pings: PingView[];
  events: GameEventView[];
}

export type ScreenName = "AUTH" | "HOME" | "LOBBY" | "PERMISSION" | "GAME" | "RESULTS";
