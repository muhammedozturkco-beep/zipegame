import type { PlayerRole, RoomPlayerView } from "../types/models";

const SHAPE_PATHS: Record<string, string> = {
  hexagon: '<polygon points="16,2 28,9 28,23 16,30 4,23 4,9" />',
  diamond: '<polygon points="16,2 30,16 16,30 2,16" />',
  shield: '<path d="M16 2 L28 7 V16 C28 23 22 28 16 30 C10 28 4 23 4 16 V7 Z" />',
  beacon: '<circle cx="16" cy="16" r="12" /><circle cx="16" cy="16" r="5" fill="#080B10" />',
  triangle: '<polygon points="16,3 29,27 3,27" />',
  octagon: '<polygon points="10,2 22,2 30,10 30,22 22,30 10,30 2,22 2,10" />',
  compass: '<polygon points="16,2 21,13 30,16 21,19 16,30 11,19 2,16 11,13" />',
  star4: '<path d="M16 2 L20 12 L30 16 L20 20 L16 30 L12 20 L2 16 L12 12 Z" />',
  chevron: '<polygon points="16,3 28,26 16,20 4,26" />',
  pulse: '<rect x="5" y="5" width="22" height="22" rx="6" />',
};

export function roleColor(role: PlayerRole, isSelf: boolean): string {
  if (role === "SEEKER") return "#EF4444";
  if (role === "SPECTATOR") return "#94A3B8";
  return isSelf ? "#38BDF8" : "#10B981";
}

export function extractShapeAndCode(markerVariant: string): { shape: string; code: string } {
  const [shape, num] = markerVariant.split("-");
  return {
    shape: SHAPE_PATHS[shape] ? shape : "hexagon",
    code: num || "01",
  };
}

export function renderPlayerBadgeSvg(
  markerVariant: string,
  role: PlayerRole,
  isSelf: boolean,
  size = 32
): string {
  const { shape, code } = extractShapeAndCode(markerVariant);
  const fill = roleColor(role, isSelf);
  const ringStroke = role === "SEEKER" ? "#FCA5A5" : isSelf ? "#BAE6FD" : "#A7F3D0";
  const path = SHAPE_PATHS[shape] || SHAPE_PATHS.hexagon;

  return `
    <svg width="${size}" height="${size}" viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <g fill="${fill}" stroke="${ringStroke}" stroke-width="2">
        ${path}
      </g>
      <text x="16" y="19" text-anchor="middle" font-size="9" font-weight="800" font-family="monospace" fill="#080B10">${code}</text>
    </svg>
  `.trim();
}

export function renderMarkerHtml(
  player: RoomPlayerView,
  isSelf: boolean,
  isStale: boolean
): string {
  const shortName = player.display_name.slice(0, 10);
  const svg = renderPlayerBadgeSvg(player.marker_variant, player.role, isSelf, 34);
  return `
    <div class="zipe-marker ${isStale ? "stale" : ""}">
      ${svg}
      <div class="zipe-marker-label">${escapeHtml(shortName)}</div>
      ${isStale ? '<div class="zipe-marker-stale-tag">Guncel degil</div>' : ""}
    </div>
  `;
}

export function renderCheckpointSvg(): string {
  return `
    <svg width="30" height="30" viewBox="0 0 30 30" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <circle cx="15" cy="15" r="12" fill="rgba(56,189,248,0.22)" stroke="#38BDF8" stroke-width="2.5" />
      <polygon points="15,6 23,15 15,24 7,15" fill="#38BDF8" />
    </svg>
  `.trim();
}

export function escapeHtml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
