import { randomUUID } from "node:crypto";
import type { Page } from "@playwright/test";
import type { CardReasonOption, MatchDetail, MatchEvent, MatchEventFields, MatchLineup, Me } from "../src/api/types";

export const reasons: CardReasonOption[] = [
  { card_type: "yellow", code: "dissent", name: "Несогласие с решением судьи", enabled: true },
  { card_type: "yellow", code: "delaying_restart", name: "Затягивание возобновления игры", enabled: false },
  { card_type: "yellow", code: "other", name: "Другое", enabled: true },
  { card_type: "red", code: "violent_conduct", name: "Агрессивное поведение", enabled: true },
  { card_type: "red", code: "other", name: "Другое", enabled: true },
];

/** Подменяется только HTTP; страницы, маршруты, формы и кэш работают настоящие. */
export async function mockApi(page: Page) {
  const m: MatchDetail = {
    id: 42, tournament: { id: 7, slug: "cup", name: "Кубок", timezone: "Asia/Yekaterinburg" },
    stage: { id: 1, name: "Лига", kind: "league", ord: 1 }, round: null, group: null,
    home_entry: { id: 11, status: "accepted", team: { id: 1, name: "Вымпел", city: "" } },
    away_entry: { id: 12, status: "accepted", team: { id: 2, name: "Восход", city: "" } },
    venue: null, scheduled_at: "2026-12-27T15:00:00Z", scheduled_end: null,
    duration_min: 60, status: "live", result_type: "played", home_score: 0, away_score: 0,
    started_at: new Date().toISOString(), finished_at: null, confirmed_at: null, events: [],
  };
  const lineup: MatchLineup = {
    match_id: 42, entry_id: 11, lineup_id: null, status: "draft", comment: "",
    players: [
      { entry_player_id: 101, player_id: 1, first_name: "Иван", last_name: "Иванов", middle_name: "",
        number: 9, is_starter: false, role: "player", selected: false },
    ],
  };
  const state = {
    m, lineup, reasons: structuredClone(reasons), eventsSent: [] as MatchEventFields[],
    lineupWrites: 0, matchError: false, openError: false, matchReadDelay: 0,
  };
  const me: Me = {
    authenticated: true, profile: { id: 1, username: "fixture", display_name: "Проверка", first_name: "", last_name: "" },
    roles: {
      organizer: { enabled: true, organizations: [] }, captain: { enabled: true, teams: [] },
      judge: { enabled: true, matches: [] }, admin: { enabled: false },
    },
  };
  await page.addInitScript(() => {
    localStorage.setItem("tp.auth", JSON.stringify({ access: "fixture-access", refresh: "fixture-refresh" }));
  });
  const makeEvent = (fields: Partial<MatchEvent> & Pick<MatchEvent, "type">): MatchEvent => ({
    id: randomUUID(), seq: m.events.length + 1, device_id: null, client_seq: null, entry_id: null,
    player: null, related_entry_player_id: null, assistant: null, goalkeeper: null, linked_event_id: null,
    shot_outcome: null, goal_kind: null, restart_kind: null, shootout_number: null, card_reason: null,
    reason_note: null, derived_from_event_id: null, period: null, clock_ms: null, minute: null, second: null,
    client_created_at: null, created_at: new Date().toISOString(), target_event_id: null,
    needs_review: false, source: "judge", voided: false, ...fields,
  });
  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const path = new URL(req.url()).pathname.replace("/api/v1", "");
    const method = req.method();
    const json = (body: unknown, status = 200) => route.fulfill({ json: body, status });
    if (path === "/me") return json(me);
    if (path === "/matches/42" && method === "GET") {
      if (state.matchReadDelay) await new Promise((resolve) => setTimeout(resolve, state.matchReadDelay));
      return state.matchError ? json({ code: "unavailable", message: "Нет доступа к матчу" }, 403) : json(m);
    }
    if (path === "/matches/42/lineups") return json({
      match_id: 42, card_reason_options: state.reasons,
      items: [11, 12].map((id) => ({
        entry_id: id, team_id: id - 10, team_name: id === 11 ? "Вымпел" : "Восход", lineup_id: null,
        status: null, comment: "", reject_reason: "", players: [{
          entry_player_id: id === 11 ? 101 : 201, player_id: id === 11 ? 1 : 2,
          name: id === 11 ? "Иванов Иван" : "Петров Пётр", number: 9, is_starter: null, role: null,
        }],
      })),
    });
    if (path === "/matches/42/lineup") {
      if (method === "PUT") {
        state.lineupWrites++;
        const body = req.postDataJSON();
        lineup.comment = body.comment;
        lineup.players = lineup.players.map((p) => ({ ...p, ...body.players.find((v: { entry_player_id: number }) => v.entry_player_id === p.entry_player_id), selected: true }));
      }
      return json(lineup);
    }
    if (path === "/matches/42/lineup/submit") {
      state.lineupWrites++;
      lineup.status = "submitted";
      return json({ lineup_id: 1, match_id: 42, entry_id: 11, status: "submitted", valid: true,
        issues: [], player_count: 1, starters_count: 1, captains_count: 1 });
    }
    if (path.startsWith("/matches/42/lease")) {
      if (path.endsWith("/lease")) m.status = "live";
      return json({ match_id: 42, lease_token: "fixture-lease", expires_at: new Date(Date.now() + 90_000).toISOString(), expires_in_seconds: 90 });
    }
    if (path === "/matches/42/events" && method === "POST") {
      const body = req.postDataJSON() as MatchEventFields;
      state.eventsSent.push(body);
      const event = makeEvent({
        ...body, entry_id: body.entry_id ?? null,
        player: body.entry_player_id ? { entry_player_id: body.entry_player_id, player_id: 1, name: "Иванов Иван", number: 9 } : null,
        card_reason: body.reason_code ? { code: body.reason_code, name: state.reasons.find((r) => r.code === body.reason_code)?.name ?? "", card_type: body.type as "yellow" | "red" } : null,
      } as MatchEvent);
      const generated: MatchEvent[] = [];
      m.events.push(event);
      if (event.type === "void") {
        const target = m.events.find((e) => e.id === event.target_event_id)!;
        target.voided = true;
        for (const derived of m.events.filter((e) => !e.voided && e.derived_from_event_id === target.id)) {
          const cancellation = makeEvent({ type: "void", target_event_id: derived.id, source: "system" });
          derived.voided = true;
          m.events.push(cancellation);
          generated.push(cancellation);
        }
      }
      if (event.type === "yellow" && m.events.filter((e) => !e.voided && e.type === "yellow" && e.player?.entry_player_id === event.player?.entry_player_id).length === 2) {
        const red = makeEvent({
          type: "red", entry_id: event.entry_id, player: event.player, period: event.period,
          card_reason: { code: "second_caution", name: "Второе предупреждение в матче", card_type: "red" },
          derived_from_event_id: event.id, source: "system",
        });
        m.events.push(red);
        generated.push(red);
      }
      m.home_score = m.events.filter((e) => !e.voided && e.type === "shot" && e.shot_outcome === "goal" && e.entry_id === 11).length;
      if (event.type === "finish") m.status = "finished";
      return json({ event, generated_events: generated, home_score: m.home_score, away_score: 0, last_seq: m.events.at(-1)?.seq }, 201);
    }
    if (path === "/matches/42/confirm") {
      m.status = "confirmed";
      return json({ id: 42, status: m.status, home_score: m.home_score, away_score: 0, confirmed_at: new Date().toISOString() });
    }
    if (path === "/organizer/tournaments/7") return json({
      id: 7, organization_id: 1, slug: "cup", name: "Кубок", season: "2026", status: "registration",
      visibility: "public", regulation: {}, registration_deadline: null, starts_on: null, ends_on: null,
    });
    if (path === "/organizer/tournaments/7/entries") return json({ items: [], total: 0 });
    if (path === "/organizer/tournaments/7/matches") return json({ items: [m], total: 1, page: 1, page_size: 100 });
    if (path === "/organizer/matches/42/open-lineups") {
      if (state.openError) return json({ code: "match_status_invalid", message: "Не удалось открыть приём" }, 409);
      m.status = "lineups_open";
      return json({ id: 42, status: m.status });
    }
    throw new Error(`Unexpected mock request: ${method} ${path}`);
  });
  return state;
}
