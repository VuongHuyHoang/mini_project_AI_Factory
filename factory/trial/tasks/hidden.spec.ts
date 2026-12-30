// Bài kiểm tra ẩn của factory. Agent không được thấy file này.
import { expect, test } from "@playwright/test";
import { signUp } from "./helper.ts";

test("[ẩn] thêm, đánh dấu xong, sửa, xóa công việc", async ({ page }) => {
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

test("[ẩn] bấm đổi trạng thái mà không lưu thì không ghi lại", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks/new");
  await page.getByTestId("tasks-title").fill("Chưa lưu");
  await page.getByTestId("tasks-save").click();
  await page.getByTestId(/^tasks-item-/).click();
  await page.getByTestId("tasks-done").click();
  await page.goto("/tasks");
  await expect(page.getByTestId(/^tasks-item-/)).toContainText("Chưa xong");
});

test("[ẩn] lưu lỗi thì hiện lỗi và giữ nội dung", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks/new");
  await page.getByTestId("tasks-save").click();
  await expect(page.getByTestId("error")).toBeVisible();
  await page.getByTestId("tasks-title").fill("Đang viết");
  await page.route("**/api/tasks", (route) => route.abort());
  await page.getByTestId("tasks-save").click();
  await expect(page.getByTestId("error")).toContainText("Không kết nối được");
  await expect(page.getByTestId("tasks-title")).toHaveValue("Đang viết");
});
