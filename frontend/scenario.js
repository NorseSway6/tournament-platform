// Реальный backend, без подмены HTTP. Создаёт отдельный проверочный турнир.
import { chromium, expect } from "@playwright/test";

const frontend = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
const password = process.env.DEMO_PASSWORD;
if (!password) throw new Error("Укажите DEMO_PASSWORD для пользователей seed_demo в окружении.");

async function api(path, { token, method = "GET", body } = {}) {
  let response;
  try {
    response = await fetch(`${backend}/api/v1${path}`, {
      method,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    throw new Error(`Backend недоступен: ${backend}. Запустите сервер и PostgreSQL по корневому README.`);
  }
  if (!response.ok) throw new Error(`${method} ${path}: HTTP ${response.status}`);
  return response.status === 204 ? null : response.json();
}

const users = await Promise.all(["demo_org", "demo_ref", "demo_cap1", "demo_cap2"].map((identifier) =>
  api("/auth/login", { method: "POST", body: { identifier, password } }),
));
const [organizer, referee, cap1, cap2] = users;
const orgApi = (path, method, body) => api(path, { token: organizer.access_token, method, body });
const orgs = await orgApi("/organizer/organizations");
const organization = orgs.items.find((org) => org.slug === "demo-liga");
if (!organization) throw new Error("Нет демо-организации. Выполните seed_demo на тестовой базе.");

const stamp = Date.now();
const tournament = await orgApi("/organizer/tournaments", "POST", {
  organization_id: organization.id, slug: `compat-${stamp}`, name: `Совместимость ${stamp}`,
  visibility: "public", regulation: { discipline: { card_reasons: ["dissent", "violent_conduct", "other"] } },
});
console.log(`Создан проверочный турнир №${tournament.id}. Он останется в тестовой базе.`);
const stage = await orgApi(`/organizer/tournaments/${tournament.id}/stages`, "POST", { ord: 1, kind: "league", name: "Проверка" });
await orgApi(`/organizer/tournaments/${tournament.id}/open-registration`, "POST");
const participants = [];
for (const [index, captain] of [cap1, cap2].entries()) {
  const token = captain.access_token;
  const team = await api("/teams", { token, method: "POST", body: { name: `Проверка ${stamp}-${index + 1}` } });
  const entry = await api(`/tournaments/${tournament.id}/entries`, { token, method: "POST", body: { team_id: team.id } });
  const roster = await api(`/entries/${entry.id}/players`, {
    token, method: "PUT", body: { players: [{ first_name: "Иван", last_name: "Проверочный", number: 9 }] },
  });
  await orgApi(`/organizer/entries/${entry.id}`, "PATCH", { status: "accepted" });
  participants.push({ team, entry, player: roster.players[0] });
}
const [home, away] = participants;
await orgApi(`/organizer/tournaments/${tournament.id}/start`, "POST");
const match = await orgApi(`/organizer/tournaments/${tournament.id}/matches`, "POST", {
  stage_id: stage.id, home_entry_id: home.entry.id, away_entry_id: away.entry.id,
  scheduled_at: new Date().toISOString(), duration_min: 60,
});
await orgApi(`/organizer/matches/${match.id}/officials`, "PUT", {
  officials: [{ official_id: referee.user.id, role: "referee" }],
});

const browser = await chromium.launch();
async function pageFor(session) {
  const context = await browser.newContext();
  if (session) await context.addInitScript(({ access, refresh }) => {
    localStorage.setItem("tp.auth", JSON.stringify({ access, refresh }));
  }, { access: session.access_token, refresh: session.refresh_token });
  return context.newPage();
}
try {
  const orgPage = await pageFor(organizer);
  const capPage = await pageFor(cap1);
  const judgePage = await pageFor(referee);
  const guestPage = await pageFor();
  await capPage.goto(`${frontend}/captain/matches/${match.id}`);
  await expect(capPage.getByRole("checkbox").first()).toBeDisabled();
  await expect(capPage.getByText("Приём заявок ещё не открыт.", { exact: false })).toBeVisible();
  await orgPage.goto(`${frontend}/organizer/tournaments/${tournament.id}?tab=matches`);
  await orgPage.getByRole("button", { name: `Открыть приём заявок: матч №${match.id}`, exact: true }).click();
  await expect(orgPage.locator(".match-row")).toContainText("Приём заявок");
  await capPage.reload();
  await capPage.getByRole("checkbox").first().check();
  await capPage.getByRole("button", { name: "К", exact: true }).first().click();
  await capPage.getByRole("button", { name: "Отправить заявку на матч", exact: true }).click();
  await expect(capPage.getByText("Заявка отправлена. Состав виден судье матча.")).toBeVisible();
  await judgePage.goto(`${frontend}/judge/matches/${match.id}`);
  await judgePage.getByRole("button", { name: /Начать матч/ }).click();
  await expect(judgePage.getByRole("button", { name: "Гол", exact: true })).toBeVisible();

  async function add(button, team, { reason, note, period = "first_half" } = {}) {
    await judgePage.getByRole("button", { name: button, exact: true }).click();
    const modal = judgePage.getByRole("dialog");
    await modal.getByLabel("Период", { exact: true }).selectOption(period);
    if (reason) await modal.getByLabel("Причина карточки").selectOption(reason);
    if (note) await modal.getByLabel("Пояснение (обязательно)").fill(note);
    await modal.getByRole("button", { name: team.team.name, exact: true }).click();
    const responsePromise = judgePage.waitForResponse((response) =>
      response.url().endsWith(`/matches/${match.id}/events`) && response.request().method() === "POST",
    );
    await modal.getByRole("button", { name: /Проверочный Иван/ }).click();
    const response = await responsePromise;
    expect(response.ok()).toBeTruthy();
    await expect(modal).toHaveCount(0);
    return { body: await response.json(), sent: response.request().postDataJSON() };
  }
  const goal = await add("Гол", home);
  expect(goal.sent).toMatchObject({ type: "shot", shot_outcome: "goal", goal_kind: "open_play", period: "first_half" });
  await add("Жёлтая", home, { reason: "dissent" });
  const caution = await add("Жёлтая", home, { reason: "other", note: "Проверка причины", period: "second_half" });
  expect(caution.body.generated_events).toEqual(expect.arrayContaining([
    expect.objectContaining({ type: "red", derived_from_event_id: caution.body.event.id, source: "system" }),
  ]));
  const red = judgePage.locator(".events li").filter({ hasText: "Удаление за вторую жёлтую" });
  await expect(red).toBeVisible();
  await expect(red.getByRole("button")).toHaveCount(0);
  await guestPage.goto(`${frontend}/matches/${match.id}`);
  await expect(guestPage.locator(".events")).toContainText("Удаление за вторую жёлтую");
  await judgePage.locator(".events li").filter({ hasText: "Жёлтая карточка" }).first()
    .getByRole("button", { name: "Удалить событие", exact: true }).click();
  await judgePage.getByRole("dialog").getByRole("button", { name: "Удалить", exact: true }).click();
  await expect(red).toHaveCount(0);
  await guestPage.reload();
  await expect(guestPage.locator(".events")).not.toContainText("Удаление за вторую жёлтую");
  await add("Красная", away, { reason: "violent_conduct", period: "second_half" });
  await judgePage.getByRole("button", { name: "Завершить матч", exact: true }).click();
  await judgePage.getByLabel("Период завершения").selectOption("second_half");
  await judgePage.getByRole("button", { name: "Завершить и подтвердить", exact: true }).click();
  await expect(judgePage.getByText("Протокол подтверждён.")).toBeVisible();
  await guestPage.reload();
  await expect(guestPage.locator(".score-banner .score")).toHaveText("1:0");
  await expect(guestPage.locator(".events")).toContainText("Красная карточка");
  const standings = await api(`/tournaments/${tournament.id}/standings`);
  expect(standings.stages.flatMap((s) => s.items)).toEqual(expect.arrayContaining([
    expect.objectContaining({ entry_id: home.entry.id, played: 1, points: 3 }),
  ]));
  console.log(`Проверка пройдена: турнир №${tournament.id}, матч №${match.id}, счёт 1:0.`);
} finally {
  await browser.close();
}
