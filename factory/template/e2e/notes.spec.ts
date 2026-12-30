import { expect, test } from "@playwright/test";
import { signUp } from "./helper.ts";

test("thêm, xem, sửa, xóa ghi chú", async ({ page }) => {
  await signUp(page);
  await page.getByTestId("nav-notes").click();
  await expect(page.getByTestId("notes-empty")).toBeVisible();

  await page.getByTestId("notes-add").click();
  await page.getByTestId("notes-title").fill("Họp nhóm");
  await page.getByTestId("notes-body").fill("9 giờ sáng");
  await page.getByTestId("notes-save").click();
  const item = page.getByTestId(/^notes-item-/);
  await expect(item).toContainText("Họp nhóm");

  await item.click();
  await expect(page.getByTestId("notes-body")).toHaveValue("9 giờ sáng");
  await page.getByTestId("notes-title").fill("Họp tổ");
  await page.getByTestId("notes-save").click();
  await expect(item).toContainText("Họp tổ");

  await item.click();
  await page.getByTestId("notes-delete").click();
  await page.getByTestId("notes-delete-confirm").click();
  await expect(page.getByTestId("notes-empty")).toBeVisible();
});

test("thiếu tiêu đề thì hiện lỗi, không mất nội dung đang viết", async ({ page }) => {
  await signUp(page);
  await page.goto("/notes/new");
  await page.getByTestId("notes-body").fill("Đang viết");
  await page.getByTestId("notes-save").click();
  await expect(page.getByTestId("error")).toBeVisible();
  await expect(page.getByTestId("notes-body")).toHaveValue("Đang viết");
});

test("phiên hết hạn thì về trang đăng nhập", async ({ page, request }) => {
  await signUp(page);
  await page.goto("/notes/new");
  await page.getByTestId("notes-title").fill("Hết phiên");
  const token = await page.evaluate(() => localStorage.getItem("token"));
  const reply = await request.post("/api/auth/logout", { headers: { authorization: `Bearer ${token}` } });
  expect(reply.status()).toBe(204);
  await page.getByTestId("notes-save").click();
  await expect(page.getByTestId("login-submit")).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("login-submit")).toBeVisible();
});

test("bấm Lưu hai lần chỉ tạo một ghi chú", async ({ page }) => {
  await signUp(page);
  await page.goto("/notes/new");
  await page.getByTestId("notes-title").fill("Một lần");
  await page.getByTestId("notes-save").evaluate((button: HTMLElement) => {
    button.click();
    button.click();
  });
  await expect(page.getByTestId(/^notes-item-/).first()).toBeVisible();
  await page.reload();
  await expect(page.getByTestId(/^notes-item-/)).toHaveCount(1);
});

test("tiếng Việt và <script> hiện đúng nguyên văn", async ({ page }) => {
  await signUp(page);
  const title = "Kế hoạch <script>window.hong = 1</script> <b>quý</b> 🎉";
  await page.goto("/notes/new");
  await page.getByTestId("notes-title").fill(title);
  await page.getByTestId("notes-save").click();
  await expect(page.getByTestId(/^notes-item-/)).toContainText(title);
  expect(await page.evaluate(() => "hong" in window)).toBe(false);
});

test("mở ghi chú không tồn tại thì báo lỗi, vẫn quay lại được", async ({ page }) => {
  await signUp(page);
  await page.goto("/notes/999999");
  await expect(page.getByTestId("error")).toContainText("Không tìm thấy");
  await page.getByTestId("back").click();
  await expect(page.getByTestId("notes-add")).toBeVisible();
});

for (const width of [375, 1280]) {
  test(`không tràn ngang ở ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await signUp(page);
    await page.goto("/notes/new");
    await page.getByTestId("notes-title").fill("a".repeat(200));
    await page.getByTestId("notes-save").click();
    const box = await page.getByTestId(/^notes-item-/).boundingBox();
    expect(box!.x).toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width).toBeLessThanOrEqual(width);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}

test("lần lưu chậm không đóng ghi chú mới đang viết", async ({ page }) => {
  await signUp(page);
  await page.getByTestId("nav-notes").click();
  await page.getByTestId("notes-add").click();
  await page.route("**/api/notes", async (route) => {
    if (route.request().method() === "POST") await new Promise((resolve) => setTimeout(resolve, 2000));
    await route.continue().catch(() => {});
  });
  await page.getByTestId("notes-title").fill("Bản đầu");
  const saved = page.waitForResponse((reply) => reply.request().method() === "POST" && reply.url().endsWith("/api/notes"));
  await page.getByTestId("notes-save").click();
  await page.getByRole("link", { name: "‹ Ghi chú" }).click(); // màn hình phía sau cũng có nút quay lại
  await page.getByTestId("notes-add").click();
  await page.getByTestId("notes-title").fill("Bản thứ hai");
  await saved;
  await page.waitForTimeout(500);
  await expect(page.getByTestId("notes-title")).toHaveValue("Bản thứ hai");
});
