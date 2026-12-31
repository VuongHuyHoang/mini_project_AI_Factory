// Bài test soạn sẵn của agent kiểm thử giả.
import { expect, test, type Page } from "@playwright/test";
import { signInAdmin, signUp } from "./helper.ts";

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

const items = (page: Page) => page.getByTestId(/^comments-item-/);

async function write(page: Page, content: string) {
  await page.getByTestId("comments-content").fill(content);
  await page.getByTestId("comments-save").click();
}

test("A10, A11, A12, A13: thêm, sửa, xóa bình luận trong góp ý", async ({ page }) => {
  await signUp(page);
  await openPost(page);
  await expect(page.getByTestId("comments-empty")).toBeVisible();
  await write(page, "Đồng ý");
  await expect(items(page)).toContainText("Đồng ý");
  await expect(items(page)).toContainText("Người thử");
  await expect(page.getByTestId("comments-content")).toHaveValue("");
  await page.reload();
  await expect(items(page)).toContainText("Đồng ý");

  await page.getByTestId(/^comments-edit-/).click();
  await expect(page.getByTestId("comments-content")).toHaveValue("Đồng ý");
  await write(page, "Rất hay");
  await expect(items(page)).toContainText("Rất hay");
  await expect(items(page)).toHaveCount(1);

  await page.getByTestId(/^comments-delete-\d+$/).click();
  await expect(items(page)).toHaveCount(1);
  await page.getByTestId(/^comments-delete-\d+-confirm$/).click();
  await expect(page.getByTestId("comments-empty")).toBeVisible();
});

test("A14: lưu lỗi thì giữ nội dung", async ({ page }) => {
  await signUp(page);
  await openPost(page);
  await expect(page.getByTestId("comments-empty")).toBeVisible();
  await page.route(/\/api\/comments/, (route) => route.abort());
  await write(page, "Đang viết");
  await expect(page.getByTestId("comments-error")).toBeVisible();
  await expect(page.getByTestId("comments-content")).toHaveValue("Đang viết");
});

test("A15: tải bình luận lỗi thì góp ý vẫn hiện", async ({ page }) => {
  await signUp(page);
  const title = await openPost(page);
  await write(page, "Đã có");
  await expect(items(page)).toHaveCount(1);
  await page.route(/\/api\/comments/, (route) => route.abort());
  await page.reload();
  await expect(page.getByTestId("comments-error")).toBeVisible();
  await expect(page.getByTestId("posts-title")).toHaveValue(title);
  await page.unroute(/\/api\/comments/);
  await page.getByTestId("comments-retry").click();
  await expect(items(page)).toContainText("Đã có");
});

test("A16: bình luận của người khác không có nút sửa, xóa, admin thì có", async ({ page, browser }) => {
  await signUp(page);
  const title = await openPost(page);
  await write(page, "Của An");
  await expect(items(page)).toHaveCount(1);
  const other = await (await browser.newContext()).newPage();
  await signUp(other);
  await other.goto("/posts");
  await row(other, title).click();
  await expect(items(other)).toContainText("Của An");
  await expect(other.getByTestId(/^comments-(edit|delete)-/)).toHaveCount(0);
  const admin = await (await browser.newContext()).newPage();
  await signInAdmin(admin);
  await admin.goto("/posts");
  await row(admin, title).click();
  await admin.getByTestId(/^comments-delete-\d+$/).click();
  await admin.getByTestId(/^comments-delete-\d+-confirm$/).click();
  await expect(admin.getByTestId("comments-empty")).toBeVisible();
});
