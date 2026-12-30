import { expect, test } from "@playwright/test";
import { PASSWORD, signUp } from "./helper.ts";

test("đăng ký, đăng xuất, đăng nhập lại", async ({ page }) => {
  const email = await signUp(page);
  await page.getByTestId("sign-out").click();
  await expect(page.getByTestId("login-submit")).toBeVisible();
  await page.getByTestId("login-email").fill(email);
  await page.getByTestId("login-password").fill(PASSWORD);
  await page.getByTestId("login-password").press("Enter");
  await expect(page.getByTestId("home")).toBeVisible();
});

test("đăng nhập sai thì hiện lỗi và ở lại trang", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("login-email").fill("member@example.com");
  await page.getByTestId("login-password").fill("sai-mat-khau");
  await page.getByTestId("login-submit").click();
  await expect(page.getByTestId("error")).toHaveText("Email hoặc mật khẩu không đúng");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByTestId("login-email")).toHaveValue("member@example.com");
});

test("chưa đăng nhập mà mở /notes thì về trang đăng nhập", async ({ page }) => {
  await page.goto("/notes");
  await expect(page.getByTestId("login-submit")).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});

test("tải lại trang vẫn còn đăng nhập", async ({ page }) => {
  await signUp(page);
  await page.reload();
  await expect(page.getByTestId("home")).toBeVisible();
});

test("mất kết nối thì báo lỗi và thử lại được", async ({ page }) => {
  await signUp(page);
  await page.route("**/api/**", (route) => route.abort());
  await page.reload();
  await expect(page.getByTestId("error")).toContainText("Không kết nối được");
  await page.unroute("**/api/**");
  await page.getByTestId("retry").click();
  await expect(page.getByTestId("home")).toBeVisible();
});

test("đăng xuất chậm không đẩy người đăng nhập sau ra ngoài", async ({ page }) => {
  await signUp(page);
  let count = 0;
  await page.route("**/api/auth/logout", async (route) => {
    // Bấm đúp: nếu có lần gọi thứ hai thì nó về sau khi người khác đã đăng nhập.
    if (++count > 1) await new Promise((resolve) => setTimeout(resolve, 2500));
    await route.continue().catch(() => {});
  });
  await page.getByTestId("sign-out").dblclick();
  await page.getByTestId("login-email").fill("member@example.com");
  await page.getByTestId("login-password").fill(PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page.getByTestId("home")).toBeVisible();
  await page.waitForTimeout(3000);
  await expect(page.getByTestId("home")).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("home")).toBeVisible();
});

test("đăng xuất ngay cả khi server không trả lời", async ({ page }) => {
  await signUp(page);
  await page.route("**/api/auth/logout", () => {});
  await page.getByTestId("sign-out").click();
  await expect(page.getByTestId("login-submit")).toBeVisible({ timeout: 3000 });
});

test("tab cũ hết phiên không xóa phiên mới của tab khác", async ({ page, context }) => {
  await signUp(page);
  const oldTab = await context.newPage();
  await oldTab.goto("/");
  await expect(oldTab.getByTestId("home")).toBeVisible();
  await page.getByTestId("sign-out").click();
  await page.getByTestId("login-email").fill("member@example.com");
  await page.getByTestId("login-password").fill(PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page.getByTestId("home")).toBeVisible();
  await oldTab.getByTestId("nav-notes").click();
  await expect(oldTab.getByTestId("login-submit")).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("home")).toBeVisible();
});
