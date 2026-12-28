import type { GoalKind, MatchEvent, Period } from "../api/types";

export const PERIOD_LABEL: Record<Period, string> = {
  first_half: "1-й тайм",
  half_time: "Перерыв",
  second_half: "2-й тайм",
  extra_time_first: "Доп. время — 1-й тайм",
  extra_time_second: "Доп. время — 2-й тайм",
  penalties: "Серия пенальти",
};

export const GOAL_KIND_LABEL: Record<GoalKind, string> = {
  open_play: "С игры",
  penalty: "С пенальти",
  direct_free_kick: "Прямым штрафным",
  other_set_piece: "С другого стандарта",
};

/** Сервер может вернуть автоматическое удаление или каскадные отмены.
 * Повторный ответ не должен дублировать события в кэше. */
export function mergeProtocolEvents(current: MatchEvent[], incoming: MatchEvent[]): MatchEvent[] {
  const byId = new Map(current.map((event) => [event.id, event]));
  for (const event of incoming) byId.set(event.id, event);
  const events = [...byId.values()];
  const voided = new Set(events.filter((event) => event.type === "void").map((event) => event.target_event_id));
  return events
    .map((event) => voided.has(event.id) ? { ...event, voided: true } : event)
    .sort((a, b) => a.seq - b.seq);
}
