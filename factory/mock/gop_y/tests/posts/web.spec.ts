// Bài test soạn sẵn của agent kiểm thử giả.
import { expect, test, type Page } from "@playwright/test";
import { signInAdmin, signUp } from "./helper.ts";

let count = 0;

/** Thêm góp ý có tiêu đề riêng rồi về danh sách. */
async function add(page: Page, category = "quy-trinh"): Promise<string> {
  const title = `Góp ý ${run}-${count++}`;
  await page.goto("/posts/new");
  await page.getByTestId("posts-title").fill(title);
  await page.getByTestId("posts-content").fill("Nội dung góp ý");
  await page.getByTestId(`posts-category-${category}`).click();
  await page.getByTestId("posts-save").click();
  await expect(row(page, title)).toBeVisible();
  return title;
}
const run = `${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
const row = (page: Page, title: string) => page.getByTestId(/^posts-item-/).filter({ hasText: title });

test("A9, A10, A11, A12: thêm, sửa, xóa góp ý", async ({ page }) => {
  await signUp(page);
  await page.getByTestId("nav-posts").click();
  await expect(page.getByTestId("posts-add")).toBeVisible();
  const title = await add(page);
  await expect(row(page, title)).toContainText("Quy trình");
  await expect(row(page, title)).toContainText("Người thử");
  await row(page, title).click();
  await expect(page.getByTestId("posts-content")).toHaveValue("Nội dung góp ý");
  await expect(page.getByTestId("posts-parts")).toBeAttached();
  await page.getByTestId("posts-title").fill(`${title} đã sửa`);
  await page.getByTestId("posts-save").click();
  await expect(row(page, `${title} đã sửa`)).toBeVisible();
  await row(page, `${title} đã sửa`).click();
  await page.getByTestId("posts-delete").click();
  await page.getByTestId("posts-delete-confirm").click();
  await expect(page.getByTestId("posts-add")).toBeVisible();
  await expect(row(page, title)).toHaveCount(0);
});

test("A13: lưu lỗi thì giữ nội dung", async ({ page }) => {
  await signUp(page);
  await page.goto("/posts/new");
  const title = `Lỗi ${run}`;
  await page.getByTestId("posts-title").fill(title);
  await page.getByTestId("posts-content").fill("Đang viết");
  await page.getByTestId("posts-category-phuc-loi").click();
  await page.route("**/api/posts", (route) => route.abort());
  await page.getByTestId("posts-save").click();
  await expect(page.getByTestId("error")).toBeVisible();
  await expect(page.getByTestId("posts-title")).toHaveValue(title);
  await expect(page.getByTestId("posts-content")).toHaveValue("Đang viết");
  await page.unroute("**/api/posts");
  await page.getByTestId("posts-save").click();
  await expect(row(page, title)).toContainText("Phúc lợi");
});

test("A14: lọc theo nhóm", async ({ page }) => {
  await signUp(page);
  const one = await add(page, "quy-trinh");
  const two = await add(page, "phuc-loi");
  await page.getByTestId("posts-filter-category-phuc-loi").click();
  await expect(row(page, one)).toHaveCount(0);
  await expect(row(page, two)).toBeVisible();
  await page.getByTestId("posts-filter-category-all").click();
  await expect(row(page, one)).toBeVisible();
});

test("A15: góp ý của người khác chỉ để đọc, admin sửa được", async ({ page, browser }) => {
  await signUp(page);
  const title = await add(page);
  const other = await (await browser.newContext()).newPage();
  await signUp(other);
  await other.goto("/posts");
  await row(other, title).click();
  await expect(other.getByTestId("posts-view-title")).toHaveText(title);
  await expect(other.getByTestId("posts-view-content")).toHaveText("Nội dung góp ý");
  await expect(other.getByTestId("posts-view-category")).toHaveText("Quy trình");
  await expect(other.getByTestId("posts-view-ownerName")).toHaveText("Người thử");
  await expect(other.getByTestId("posts-parts")).toBeAttached();
  await expect(other.getByTestId("posts-save")).toHaveCount(0);
  await expect(other.getByTestId("posts-delete")).toHaveCount(0);
  const admin = await (await browser.newContext()).newPage();
  await signInAdmin(admin);
  await admin.goto("/posts");
  await row(admin, title).click();
  await admin.getByTestId("posts-title").fill(`${title} admin sửa`);
  await admin.getByTestId("posts-save").click();
  await expect(row(admin, `${title} admin sửa`)).toBeVisible();
});
