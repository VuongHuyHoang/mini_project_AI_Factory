// Bài test soạn sẵn của agent kiểm thử giả.
import { expect, test, type Page } from "@playwright/test";
import { signUp } from "./helper.ts";

const run = `${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
let count = 0;
const row = (page: Page, title: string) => page.getByTestId(/^posts-item-/).filter({ hasText: title });

/** Tạo góp ý riêng rồi mở nó. Trả về tiêu đề. */
async function openPost(page: Page): Promise<string> {
  const title = `Cha ${run}-${count++}`;
  await page.goto("/posts/new");
  await page.getByTestId("posts-title").fill(title);
  await page.getByTestId("posts-content").fill("Mẫu");
  await page.getByTestId("posts-category-moi-truong").click();
  await page.getByTestId("posts-save").click();
  await row(page, title).click();
  await expect(page.getByTestId("posts-title")).toHaveValue(title);
  return title;
}

test("A6, A7: ủng hộ rồi bỏ ủng hộ", async ({ page }) => {
  await signUp(page);
  await openPost(page);
  const [button, number] = [page.getByTestId("votes-toggle"), page.getByTestId("votes-count")];
  await expect(number).toHaveText("0");
  await button.click();
  await expect(number).toHaveText("1");
  await expect(button).toHaveAttribute("aria-checked", "true");
  await page.reload();
  await expect(number).toHaveText("1");
  await expect(button).toHaveAttribute("aria-checked", "true");
  await button.click();
  await expect(number).toHaveText("0");
  await expect(button).toHaveAttribute("aria-checked", "false");
});

test("A8: lỗi thì giữ nguyên số đếm", async ({ page }) => {
  await signUp(page);
  await openPost(page);
  await expect(page.getByTestId("votes-count")).toHaveText("0");
  await page.route(/\/api\/votes/, (route) => route.abort());
  await page.getByTestId("votes-toggle").click();
  await expect(page.getByTestId("votes-error")).toBeVisible();
  await expect(page.getByTestId("votes-count")).toHaveText("0");
  await expect(page.getByTestId("votes-toggle")).toHaveAttribute("aria-checked", "false");
});
