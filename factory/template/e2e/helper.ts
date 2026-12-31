import { expect, type Page } from "@playwright/test";

export const PASSWORD = "mat-khau-mau";
let count = 0;

/** Đăng nhập tài khoản admin mẫu và chờ vào trang chính. */
export async function signInAdmin(page: Page): Promise<void> {
  await page.goto("/login");
  await page.getByTestId("login-email").fill("admin@example.com");
  await page.getByTestId("login-password").fill(PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page.getByTestId("home")).toBeVisible();
}

/** Đăng ký một người dùng mới và chờ vào trang chính. Trả về email. */
export async function signUp(page: Page): Promise<string> {
  const email = `e2e-${process.pid}-${Date.now()}-${count++}@example.com`;
  await page.goto("/register");
  await page.getByTestId("register-name").fill("Người thử");
  await page.getByTestId("register-email").fill(email);
  await page.getByTestId("register-password").fill(PASSWORD);
  await page.getByTestId("register-submit").click();
  await expect(page.getByTestId("home")).toBeVisible();
  return email;
}
