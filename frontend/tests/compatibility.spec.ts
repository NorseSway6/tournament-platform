import { expect, test } from "@playwright/test";
import { mockApi } from "./mock-api";

test("гол: shot + goal_kind + выбранный период, виден гостю после перезагрузки", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/judge/matches/42");
  await page.getByRole("button", { name: "Гол", exact: true }).click();
  const modal = page.getByRole("dialog");
  await modal.getByLabel("Период", { exact: true }).selectOption("extra_time_first");
  await modal.getByLabel("Как забит гол").selectOption("direct_free_kick");
  await modal.getByRole("button", { name: "Вымпел", exact: true }).click();
  await modal.getByRole("button", { name: /Иванов Иван/ }).click();
  await expect(modal).toHaveCount(0);
  expect(state.eventsSent[0]).toMatchObject({ type: "shot", shot_outcome: "goal", goal_kind: "direct_free_kick", period: "extra_time_first", entry_id: 11, entry_player_id: 101 });
  expect(state.eventsSent[0]).not.toHaveProperty("reason_code");
  await page.goto("/matches/42");
  await expect(page.locator(".events")).toContainText("Гол");
  await expect(page.locator(".events")).toContainText("Прямым штрафным");
  await expect(page.locator(".events")).toContainText("Доп. время — 1-й тайм");
  await page.reload();
  await expect(page.locator(".events li")).toHaveCount(1);
  await expect(page.locator(".score-banner .score")).toHaveText("1:0");
});

test("карточка: причины по типу и регламенту, Другое требует непустое пояснение", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/judge/matches/42");
  await page.getByRole("button", { name: "Жёлтая", exact: true }).click();
  const modal = page.getByRole("dialog");
  await expect(modal.getByLabel("Причина карточки").locator("option")).toHaveText(["Выберите причину", "Несогласие с решением судьи", "Другое"]);
  await modal.getByLabel("Период", { exact: true }).selectOption("half_time");
  await modal.getByRole("button", { name: "Вымпел", exact: true }).click();
  const player = modal.getByRole("button", { name: /Иванов Иван/ });
  await expect(player).toBeDisabled();
  await modal.getByLabel("Причина карточки").selectOption("other");
  await modal.getByLabel("Пояснение (обязательно)").fill("   ");
  await expect(player).toBeDisabled();
  expect(state.eventsSent).toHaveLength(0);
  await modal.getByLabel("Пояснение (обязательно)").fill("  Срыв возобновления  ");
  await player.click();
  await expect(modal).toHaveCount(0);
  expect(state.eventsSent[0]).toMatchObject({ type: "yellow", period: "half_time", reason_code: "other", reason_note: "Срыв возобновления" });
  await expect(page.locator(".events")).toContainText("Перерыв · Другое · Срыв возобновления");
});

test("вторая жёлтая: generated_events видны сразу, автоматическую красную отменяет только отмена жёлтой", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/judge/matches/42");
  for (let i = 0; i < 2; i++) {
    await page.getByRole("button", { name: "Жёлтая", exact: true }).click();
    const modal = page.getByRole("dialog");
    await modal.getByLabel("Период", { exact: true }).selectOption("second_half");
    await modal.getByLabel("Причина карточки").selectOption("dissent");
    await modal.getByRole("button", { name: "Вымпел", exact: true }).click();
    if (i === 1) state.matchReadDelay = 3000;
    await modal.getByRole("button", { name: /Иванов Иван/ }).click();
    await expect(modal).toHaveCount(0);
  }
  const dismissal = page.locator(".events li").filter({ hasText: "Удаление за вторую жёлтую" });
  await expect(dismissal).toBeVisible({ timeout: 1500 });
  await expect(dismissal).toContainText("Автоматически");
  await expect(dismissal.getByRole("button")).toHaveCount(0);
  expect(state.eventsSent.map((e) => e.type)).toEqual(["yellow", "yellow"]);
  const secondCaution = state.eventsSent[1].id;
  await page.locator(".events li").filter({ hasText: "Жёлтая карточка" }).first().getByRole("button", { name: "Удалить событие" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Удалить", exact: true }).click();
  await expect(dismissal).toHaveCount(0, { timeout: 1500 });
  expect(state.eventsSent[2]).toMatchObject({ type: "void", target_event_id: secondCaution });
  state.matchReadDelay = 0;
  await page.goto("/matches/42");
  await expect(page.locator(".events li")).toHaveCount(1);
  await expect(page.locator(".events")).not.toContainText("Удаление");
});

test("прямая красная: только её причины, пояснение очищается при смене причины", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/judge/matches/42");
  await page.getByRole("button", { name: "Красная", exact: true }).click();
  const modal = page.getByRole("dialog");
  await expect(modal.getByLabel("Причина карточки").locator("option")).toHaveText(["Выберите причину", "Агрессивное поведение", "Другое"]);
  await modal.getByLabel("Причина карточки").selectOption("other");
  await modal.getByLabel("Пояснение (обязательно)").fill("Временное пояснение");
  await modal.getByLabel("Причина карточки").selectOption("violent_conduct");
  await modal.getByRole("button", { name: "Вымпел", exact: true }).click();
  await modal.getByRole("button", { name: /Иванов Иван/ }).click();
  await expect(modal).toHaveCount(0);
  expect(state.eventsSent[0]).toMatchObject({ type: "red", reason_code: "violent_conduct", period: "first_half" });
  expect(state.eventsSent[0]).not.toHaveProperty("reason_note");
  await expect(page.locator(".events")).toContainText("Красная карточка");
});

test("при пустом каталоге карточку отправить нельзя", async ({ page }) => {
  const state = await mockApi(page);
  state.reasons = [];
  await page.goto("/judge/matches/42");
  await page.getByRole("button", { name: "Жёлтая", exact: true }).click();
  const modal = page.getByRole("dialog");
  await modal.getByRole("button", { name: "Вымпел", exact: true }).click();
  await expect(modal.getByRole("button", { name: /Иванов Иван/ })).toBeDisabled();
  await expect(modal).toContainText("Причины недоступны");
  expect(state.eventsSent).toHaveLength(0);
});

test("капитан: scheduled закрыт, после открытия можно отправить состав", async ({ page }) => {
  const state = await mockApi(page);
  state.m.status = "scheduled";
  await page.goto("/captain/matches/42");
  await expect(page.getByText("Приём заявок ещё не открыт.", { exact: false })).toBeVisible();
  await expect(page.getByRole("checkbox")).toBeDisabled();
  await expect(page.getByRole("button", { name: "Отправить заявку на матч" })).toHaveCount(0);
  expect(state.lineupWrites).toBe(0);
  state.m.status = "lineups_open";
  await page.reload();
  await expect(page.getByText("Приём заявок на матч открыт.", { exact: true })).toBeVisible();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "К", exact: true }).click();
  await page.getByRole("button", { name: "Отправить заявку на матч" }).click();
  await expect(page.getByText("Заявка отправлена. Состав виден судье матча.")).toBeVisible();
  expect(state.lineupWrites).toBe(2);
});

test("капитан: закрытие приёма между загрузкой и нажатием не отправляет PUT/POST", async ({ page }) => {
  const state = await mockApi(page);
  state.m.status = "lineups_open";
  await page.goto("/captain/matches/42");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "К", exact: true }).click();
  state.m.status = "live";
  await page.getByRole("button", { name: "Отправить заявку на матч" }).click();
  await expect(page.getByRole("alert")).toContainText("Приём заявок на матч закрыт или статус не удалось проверить");
  expect(state.lineupWrites).toBe(0);
});

test("капитан: ошибка загрузки матча запрещает отправку", async ({ page }) => {
  const state = await mockApi(page);
  state.matchError = true;
  await page.goto("/captain/matches/42");
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByRole("checkbox")).toBeDisabled();
  await expect(page.getByRole("button", { name: "Отправить заявку на матч" })).toHaveCount(0);
  expect(state.lineupWrites).toBe(0);
});

test("организатор: ошибка открытия видна, повторная попытка меняет статус матча", async ({ page }) => {
  const state = await mockApi(page);
  state.m.status = "postponed";
  state.openError = true;
  await page.goto("/organizer/tournaments/7?tab=matches");
  const open = page.getByRole("button", { name: "Открыть приём заявок: матч №42", exact: true });
  await open.click();
  await expect(page.getByRole("alert")).toContainText("Не удалось открыть приём");
  expect(state.m.status).toBe("postponed");
  state.openError = false;
  await open.click();
  await expect(open).toHaveCount(0);
  await expect(page.locator(".match-row")).toContainText("Приём заявок");
});

test("завершение передаёт выбранный период и подтверждает результат", async ({ page }) => {
  const state = await mockApi(page);
  await page.goto("/judge/matches/42");
  await page.getByRole("button", { name: "Завершить матч", exact: true }).click();
  await page.getByLabel("Период завершения").selectOption("second_half");
  await page.getByRole("button", { name: "Завершить и подтвердить", exact: true }).click();
  await expect(page.getByText("Протокол подтверждён.")).toBeVisible();
  expect(state.eventsSent[0]).toMatchObject({ type: "finish", period: "second_half" });
});
