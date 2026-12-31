// Bài test soạn sẵn của agent kiểm thử giả.
import { expect, test } from "@playwright/test";
import { signUp } from "./helper.ts";

test("A9, A10, A11, A12: thêm, đánh dấu xong, sửa, xóa công việc", async ({ page }) => {
  await signUp(page);
  await expect(page.getByTestId("nav-tasks")).toContainText("Công việc");
  await page.getByTestId("nav-tasks").click();
  await expect(page.getByTestId("tasks-empty")).toBeVisible();
  await page.getByTestId("tasks-add").click();
  await expect(page).toHaveURL(/\/tasks\/new$/);
  await page.getByTestId("tasks-title").fill("Viết báo cáo");
  await page.getByTestId("tasks-save").click();
  const item = page.getByTestId(/^tasks-item-/);
  await expect(item).toContainText("Viết báo cáo");
  await expect(item).toContainText("Chưa xong");

  await item.click();
  await expect(page.getByTestId("tasks-parts")).toBeAttached();
  await page.getByTestId("tasks-done").click();
  await page.getByTestId("tasks-title").fill("Nộp báo cáo");
  await page.getByTestId("tasks-save").click();
  await expect(item).toContainText("Nộp báo cáo");
  await expect(item).toContainText("Đã xong");

  await item.click();
  await page.getByTestId("tasks-done").click();
  await page.getByTestId("tasks-save").click();
  await expect(item).toContainText("Chưa xong");

  await item.click();
  await page.getByTestId("tasks-delete").click();
  await page.getByTestId("tasks-delete-confirm").click();
  await expect(page.getByTestId("tasks-empty")).toBeVisible();
});

test("A16: bấm đổi trạng thái mà không lưu thì không ghi lại", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks/new");
  await page.getByTestId("tasks-title").fill("Chưa lưu");
  await page.getByTestId("tasks-save").click();
  await page.getByTestId(/^tasks-item-/).click();
  await page.getByTestId("tasks-done").click();
  await page.goto("/tasks");
  await expect(page.getByTestId(/^tasks-item-/)).toContainText("Chưa xong");
});

test("A13: lưu lỗi thì hiện lỗi và giữ nội dung", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks/new");
  await page.getByTestId("tasks-save").click();
  await expect(page.getByTestId("error")).toBeVisible();
  await page.getByTestId("tasks-title").fill("Đang viết");
  await page.getByTestId("tasks-done").click();
  await page.route("**/api/tasks", (route) => route.abort());
  await page.getByTestId("tasks-save").click();
  await expect(page.getByTestId("error")).toContainText("Không kết nối được");
  await expect(page.getByTestId("tasks-title")).toHaveValue("Đang viết");
  await expect(page.getByTestId("tasks-done")).toContainText("Đã xong");
});

test("A14: lọc theo trạng thái", async ({ page }) => {
  await signUp(page);
  for (const [title, done] of [["Việc một", false], ["Việc hai", true]] as const) {
    await page.goto("/tasks/new");
    await page.getByTestId("tasks-title").fill(title);
    if (done) await page.getByTestId("tasks-done").click();
    await page.getByTestId("tasks-save").click();
    await expect(page.getByText(title)).toBeVisible();
  }
  const items = page.getByTestId(/^tasks-item-/);
  await page.getByTestId("tasks-filter-done-true").click();
  await expect(items).toHaveCount(1);
  await expect(items).toContainText("Việc hai");
  await page.getByTestId("tasks-filter-done-false").click();
  await expect(items).toContainText("Việc một");
  await page.getByTestId("tasks-filter-done-all").click();
  await expect(items).toHaveCount(2);
});

test("A15: lọc không ra kết quả thì báo khác với danh sách trống", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks/new");
  await page.getByTestId("tasks-title").fill("Việc một");
  await page.getByTestId("tasks-save").click();
  await expect(page.getByTestId(/^tasks-item-/)).toHaveCount(1);
  await page.getByTestId("tasks-filter-done-true").click();
  await expect(page.getByTestId("tasks-no-match")).toBeVisible();
  await expect(page.getByTestId("tasks-empty")).toHaveCount(0);
});
