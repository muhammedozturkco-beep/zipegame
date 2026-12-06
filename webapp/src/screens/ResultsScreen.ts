import { tr } from "../i18n/tr";
import { escapeHtml } from "../map/markers";
import { store } from "../state/store";
import { svgIcon } from "../utils/icons";

export function renderResultsScreen(
  container: HTMLElement,
  onPlayAgain: () => void,
  onReturnHome: () => void
): void {
  const { snapshot, user } = store.get();
  if (!snapshot || !user) return;

  const game = snapshot.game;
  const selfPlayer = snapshot.players.find((p) => p.user_id === user.id);
  const caughtCount = snapshot.players.filter((p) => p.caught_at !== null).length;

  let winnerLabel = tr.results.winnerNone;
  if (game.winner_team === "HUNTERS") winnerLabel = tr.results.winnerHunters;
  else if (game.winner_team === "HIDERS") winnerLabel = tr.results.winnerHiders;

  let durationText = "-";
  if (game.started_at && game.finished_at) {
    const sec = Math.max(0, Math.round((new Date(game.finished_at).getTime() - new Date(game.started_at).getTime()) / 1000));
    const min = Math.floor(sec / 60);
    const rem = sec % 60;
    durationText = `${min} dk ${rem} sn`;
  }

  container.innerHTML = `
    <div class="screen">
      <div class="scroll-area" style="justify-content:center;padding-bottom:24px;">
        <div class="card-elevated" style="text-align:center;display:flex;flex-direction:column;gap:12px;">
          <div style="display:flex;justify-content:center;color:var(--accent-primary);">
            ${svgIcon("shield", 40)}
          </div>
          <div>
            <div class="label" style="margin-bottom:4px;">${tr.results.title}</div>
            <h1 style="margin:0;font-size:22px;">${winnerLabel}</h1>
            <div style="font-size:12px;color:var(--text-secondary);margin-top:4px;">
              Neden: ${escapeHtml(String(game.finish_reason || "-"))}
            </div>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;text-align:left;">
            <div class="card">
              <div class="label">${tr.results.durationLabel}</div>
              <div style="font-weight:700;font-size:16px;">${durationText}</div>
            </div>
            <div class="card">
              <div class="label">${tr.results.caughtCountLabel}</div>
              <div style="font-weight:700;font-size:16px;">${caughtCount}</div>
            </div>
          </div>

          <div class="card" style="text-align:left;">
            <div class="label">${tr.results.personalStats}</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <span class="pill">${tr.results.catchesMade}: ${selfPlayer?.catches_count ?? 0}</span>
              <span class="pill">${tr.results.checkpointsReached}: ${selfPlayer?.checkpoints_reached ?? 0}</span>
              <span class="pill">Rol: ${selfPlayer ? tr.game.roles[selfPlayer.role] || selfPlayer.role : "-"}</span>
            </div>
          </div>

          <div style="display:flex;flex-direction:column;gap:8px;">
            <button class="btn btn-primary btn-block" id="res-again-btn">${svgIcon("plus", 16)} ${tr.results.playAgain}</button>
            <button class="btn btn-ghost btn-block" id="res-home-btn">${svgIcon("home", 16)} ${tr.results.returnHome}</button>
          </div>
        </div>
      </div>
    </div>
  `;

  container.querySelector("#res-again-btn")?.addEventListener("click", onPlayAgain);
  container.querySelector("#res-home-btn")?.addEventListener("click", onReturnHome);
}
