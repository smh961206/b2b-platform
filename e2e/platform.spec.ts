import { expect, test } from "@playwright/test";

const supplierBase = process.env.E2E_SUPPLIER_BASE ?? "http://127.0.0.1:5174";
const customerBase = process.env.E2E_CUSTOMER_BASE ?? "http://127.0.0.1:5175";

async function login(page: import("@playwright/test").Page, account: string) {
  await page.getByLabel("登录账号").fill(account);
  await page.getByLabel("密码").fill("DemoPass123!");
  await page.getByRole("button", { name: "进入协同端" }).click();
}

test("admin logs in and uses real organization, member, and WeChat pages", async ({
  page,
}) => {
  await page.goto("/admin/");
  await login(page, "admin@demo.local");

  await expect(
    page.getByRole("heading", { name: "鼎昇供应链演示" }),
  ).toBeVisible();
  await expect(page.getByText("Mock 隔离")).toBeVisible();

  await page.getByRole("menuitem", { name: "企业关系" }).click();
  await expect(page.getByRole("table").getByText("华材工业演示")).toBeVisible();
  await expect(page.getByRole("table").getByText("远航制造演示")).toBeVisible();
  await expect(page.getByText("已登记合作企业")).toHaveCount(0);
  await expect(page.getByText("待处理企业档案")).toHaveCount(0);

  const newOrganizationName = `E2E合作企业-${Date.now()}`;
  await page.getByRole("button", { name: "新增合作企业" }).click();
  await page.getByLabel("企业简称").fill(newOrganizationName);
  await page.getByLabel("法定名称").fill(`${newOrganizationName}有限公司`);
  await page
    .getByRole("dialog", { name: "新增合作企业并建立合作关系" })
    .getByRole("combobox", { name: "合作身份" })
    .click();
  const supplierOption = page
    .locator(".ant-select-dropdown:visible .ant-select-item-option")
    .filter({ hasText: "上游供应商" });
  await expect(supplierOption).toBeVisible();
  await supplierOption.click();
  await page.getByRole("button", { name: "创建并生成建群任务" }).click();
  await expect(page.getByText(/合作企业已创建，关系编号 SUP-/)).toBeVisible();
  const createdRow = page.getByRole("row", {
    name: new RegExp(newOrganizationName),
  });
  await expect(createdRow.getByText("上游供应商")).toBeVisible();
  await expect(createdRow.getByText("群待激活")).toBeVisible();

  await expect(
    page
      .getByRole("table")
      .getByText(new RegExp(`SUP-\\d{8}-[A-F0-9]{6}`))
      .first(),
  ).toBeVisible();

  await page.getByRole("menuitem", { name: "成员与岗位" }).click();
  await expect(page.getByText("演示管理员")).toBeVisible();

  const contactName = `E2E微信联系人-${Date.now()}`;
  await page.getByRole("button", { name: "添加微信联系人" }).click();
  await page.getByLabel("联系人姓名").fill(contactName);
  await page.getByLabel("业务身份（可选）").fill("E2E 合成成员");
  await page.getByRole("button", { name: "创建联系人" }).click();
  await expect(
    page.getByText("仅微信联系人已创建，可为其发起身份验证"),
  ).toBeVisible();

  const contactRow = page.getByRole("row", { name: new RegExp(contactName) });
  await contactRow.getByRole("button", { name: "绑定微信" }).click();
  await page.getByLabel("微信显示名").fill(`${contactName}-微信`);
  await page.getByLabel("稳定外部标识（有则填写）").fill(`wx-${contactName}`);
  await page.getByRole("button", { name: "生成一次性验证码" }).click();
  const challengeText = await page
    .getByText(/一次性验证码：\d{6}/)
    .textContent();
  const challengeCode = challengeText?.match(/\d{6}/)?.[0];
  expect(challengeCode).toHaveLength(6);
  await page.getByPlaceholder("输入 6 位验证码").fill(challengeCode!);
  await page.getByRole("button", { name: "验证并绑定" }).click();
  await expect(page.getByText("仅微信联系人身份已验证")).toBeVisible();

  await page.getByRole("menuitem", { name: "微信专属群" }).click();
  await expect(page.getByText("鼎昇 × 华材 · 上游演示群")).toBeVisible();
  await expect(page.getByText("鼎昇 × 远航 · 下游演示群")).toBeVisible();

  await page.getByRole("menuitem", { name: "任务与审计" }).click();
  await expect(page.getByRole("tab", { name: "任务" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "审计" })).toBeVisible();
});

test("supplier portal is isolated from the customer organization", async ({
  page,
}) => {
  await page.goto(`${supplierBase}/supplier/`);
  await login(page, "supplier@demo.local");

  await expect(
    page.getByRole("heading", { name: "华材工业演示" }),
  ).toBeVisible();
  await page.getByRole("menuitem", { name: "合作关系" }).click();
  await expect(page.getByRole("table").getByText("华材工业演示")).toBeVisible();
  await expect(page.getByRole("table").getByText("远航制造演示")).toHaveCount(
    0,
  );
});

test("customer portal uses its own organization and role navigation", async ({
  page,
}) => {
  await page.goto(`${customerBase}/customer/`);
  await login(page, "customer@demo.local");

  await expect(
    page.getByRole("heading", { name: "远航制造演示" }),
  ).toBeVisible();
  await page.getByRole("menuitem", { name: "合作关系" }).click();
  await expect(page.getByRole("table").getByText("远航制造演示")).toBeVisible();
  await expect(page.getByRole("table").getByText("华材工业演示")).toHaveCount(
    0,
  );
});

test("mobile layout exposes bottom navigation after login", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/admin/");
  await login(page, "admin@demo.local");

  await expect(
    page.getByRole("navigation", { name: "移动端主导航" }),
  ).toBeVisible();
  await page
    .getByRole("navigation", { name: "移动端主导航" })
    .getByRole("button", { name: "微信专属群" })
    .click();
  await expect(page.getByText("鼎昇 × 华材 · 上游演示群")).toBeVisible();
});
