// Factory đặt tạm file này vào e2e/ của app để chụp các màn hình với dữ liệu mẫu, xong thì xóa.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { PASSWORD } from "./helper.ts";

type Screen = { id: string; as: "owner" | "other" | null; path: string; wait: string };
type Seed = { feature: string; parent: string | null; kind: string | null; mixed: boolean; items: Record<string, unknown>[] };
const plan: { out: string; seeds: Seed[]; screens: Screen[] } = JSON.parse(readFileSync(process.env.SHOTS_PLAN!, "utf-8"));
const SIZES = { "may-tinh": { width: 1280, height: 800 }, "dien-thoai": { width: 390, height: 844 } };
const PEOPLE = { owner: { name: "Nguyễn Minh Anh", email: "minh-anh@example.com" }, other: { name: "Trần Quốc Bảo", email: "quoc-bao@example.com" } };

async function call(api: APIRequestContext, method: string, path: string, token: string, data?: unknown) {
  const reply = await api.fetch(path, { method, data, headers: token ? { authorization: `Bearer ${token}` } : {} });
  if (!reply.ok()) throw new Error(`${method} ${path}: ${reply.status()}`);
  return reply.json();
}

/** Tạo dữ liệu bằng tài khoản owner. Mục con và lượt bật nằm ở mục mới nhất của chức năng cha. */
async function seed(api: APIRequestContext) {
  const tokens: Record<string, string> = {}, first: Record<string, number> = {};
  for (const [who, person] of Object.entries(PEOPLE)) {
    tokens[who] = (await call(api, "POST", "/api/auth/register", "", { ...person, password: PASSWORD })).token;
  }
  for (const { feature, parent, kind, mixed, items } of plan.seeds) {
    const parentId = parent ? first[parent] : undefined;
    if (kind === "toggle") {
      await call(api, "PUT", `/api/${feature}/${parentId}`, tokens.owner!);
      continue;
    }
    for (const [i, item] of items.entries()) {
      const who = mixed && i % 2 ? tokens.other! : tokens.owner!;
      first[feature] = (await call(api, "POST", `/api/${feature}`, who, parent ? { ...item, parentId } : item)).id;
    }
  }
  return first;
}

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByTestId("login-email").fill(email);
  await page.getByTestId("login-password").fill(PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page.getByTestId("home")).toBeVisible();
}

test("chụp màn hình", async ({ browser, request }) => {
  test.setTimeout(150_000);
  const ids = await seed(request);
  const done: object[] = [];
  for (const [size, viewport] of Object.entries(SIZES)) {
    for (const who of [null, "owner", "other"] as const) {
      const screens = plan.screens.filter((screen) => screen.as === who);
      if (!screens.length) continue;
      const context = await browser.newContext({ viewport, reducedMotion: "reduce" });
      const page = await context.newPage();
      if (who) await signIn(page, PEOPLE[who].email);
      for (const screen of screens) {
        const id = `${screen.id}-${size}`;
        try {
          await page.goto(screen.path.replace(/:(.+)$/, (_, feature: string) => String(ids[feature])));
          await expect(page.getByTestId(screen.wait).first()).toBeVisible();
          await page.waitForLoadState("networkidle");
          // Trang cuộn bên trong một khung, nên kéo cao cửa sổ để thấy hết nội dung.
          const measured = await page.evaluate(() => {
            const boxes = [...document.querySelectorAll<HTMLElement>("body *")];
            const extra = Math.max(0, ...boxes.filter((b) => /auto|scroll/.test(getComputedStyle(b).overflowY)).map((b) => b.scrollHeight - b.clientHeight));
            const wide = boxes.filter((b) => b.getBoundingClientRect().right > innerWidth + 1 && b.getBoundingClientRect().width > 0);
            return { extra, overflow: wide.length > 0 };
          });
          await page.setViewportSize({ width: viewport.width, height: Math.min(viewport.height + measured.extra, 2400) });
          await page.screenshot({ path: join(plan.out, `${id}.jpg`), type: "jpeg", quality: 80 });
          await page.setViewportSize(viewport);
          done.push({ id, screen: screen.id, size, overflow: measured.overflow });
        } catch (error) {
          done.push({ id, screen: screen.id, size, error: String(error).slice(0, 200) });
        }
      }
      await context.close();
    }
  }
  writeFileSync(join(plan.out, "shots.json"), JSON.stringify(done));
});
