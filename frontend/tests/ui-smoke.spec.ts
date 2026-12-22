import { test, expect } from "@playwright/test";

const BASE_URL = "http://localhost:5173";

test.describe("فرازنام - تست اولیه رابط کاربری", () => {
  test("صفحه اصلی و اطلاعات پروژه‌ها بارگذاری می‌شوند", async ({ page }) => {
    const response = await page.goto(BASE_URL);

    expect(response?.status()).toBe(200);
    await expect(
      page.getByRole("heading", { name: "پروژه‌ها", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("فرازنام").first()).toBeVisible();
    await expect(
      page.getByRole("button", { name: /پروژه جدید/ }),
    ).toBeVisible();
  });

  test("دکمه پروژه جدید فرم را باز و بسته می‌کند", async ({ page }) => {
    await page.goto(BASE_URL);

    await page.getByRole("button", { name: /پروژه جدید/ }).click();

    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(
      dialog.getByRole("heading", { name: "ایجاد پروژه جدید" }),
    ).toBeVisible();

    await expect(dialog.locator('input[maxlength="200"]')).toBeVisible();
    await expect(dialog.locator("select")).toBeVisible();

    await dialog.getByRole("button", { name: "انصراف" }).click();
    await expect(dialog).toBeHidden();
  });

  test("دکمه انواع پروژه فرم مربوطه را باز و بسته می‌کند", async ({ page }) => {
    await page.goto(BASE_URL);

    await page.getByRole("button", { name: /انواع پروژه/ }).click();
    await page
      .getByRole("button", {
        name: /\u0646\u0648\u0639 \u067e\u0631\u0648\u0698\u0647 \u062c\u062f\u06cc\u062f/,
      })
      .click();

    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(
      dialog.getByRole("heading", { name: "ثبت نوع پروژه" }),
    ).toBeVisible();

    await expect(dialog.locator('input[maxlength="50"]')).toBeVisible();
    await expect(dialog.locator('input[maxlength="100"]')).toBeVisible();

    await dialog.getByRole("button", { name: "انصراف" }).click();
    await expect(dialog).toBeHidden();
  });

  test("API فهرست پروژه‌ها و انواع پروژه پاسخ موفق می‌دهد", async ({
    request,
  }) => {
    const projectsResponse = await request.get(
      `${BASE_URL}/api/v1/projects?skip=0&limit=50`,
    );
    const typesResponse = await request.get(`${BASE_URL}/api/v1/project-types`);

    expect(projectsResponse.status()).toBe(200);
    expect(typesResponse.status()).toBe(200);

    const projects = await projectsResponse.json();
    const types = await typesResponse.json();

    expect(
      Array.isArray(projects) || Array.isArray(projects.items),
    ).toBeTruthy();
    expect(Array.isArray(types) || Array.isArray(types.items)).toBeTruthy();
  });

  test("ارسال فرم پروژه بدون فیلدهای ضروری انجام نمی‌شود", async ({ page }) => {
    await page.goto(BASE_URL);
    await page.getByRole("button", { name: /پروژه جدید/ }).click();

    const dialog = page.getByRole("dialog");
    const submitButton = dialog.getByRole("button", { name: "ثبت پروژه" });

    const requiredFields = dialog.locator("[required]");
    await expect(requiredFields).toHaveCount(2);
    for (const field of await requiredFields.all()) {
      expect(
        await field.evaluate((element) =>
          (element as HTMLInputElement | HTMLSelectElement).checkValidity(),
        ),
      ).toBeFalsy();
    }
  });
});

test("یکپارچگی کامل مدیریت اطلاعات پروژه از طریق رابط کاربری", async ({
  page,
  request,
}) => {
  test.setTimeout(60000);

  const typesResponse = await request.get(`${BASE_URL}/api/v1/project-types`);
  expect(typesResponse.status()).toBe(200);

  const types = await typesResponse.json();
  const projectType = types.find(
    (item: { code: string; is_active: boolean }) =>
      item.code === "TEST-OFF" && item.is_active,
  );
  expect(projectType).toBeTruthy();

  const suffix = Date.now();
  const projectName = `E2E - PDM02 Test ${suffix}`;
  const partyName = `E2E Organization ${suffix}`;
  const contactName = `E2E Contact ${suffix}`;
  const identifierValue = `E2E-${suffix}`;

  await page.goto(BASE_URL);
  await page.getByRole("button", { name: /پروژه جدید/ }).click();

  const dialog = page.getByRole("dialog");
  await dialog.locator('input[maxlength="200"]').fill(projectName);
  await dialog.locator("select").selectOption(projectType.id);
  await dialog.getByRole("button", { name: "ثبت پروژه" }).click();
  await expect(dialog).toBeHidden();

  await page.getByRole("button", { name: projectName, exact: true }).click();
  await expect(page.getByRole("heading", { name: projectName })).toBeVisible();

  // ثبت سازمان
  await page.getByPlaceholder("نام شخص یا سازمان").fill(partyName);
  await page.getByRole("button", { name: "＋ افزودن" }).click();

  const partyCard = page.locator("article").filter({ hasText: partyName });
  await expect(partyCard).toBeVisible();

  // ثبت نقش اصلی
  const roleForm = partyCard.locator("form").nth(0);
  await roleForm.getByPlaceholder(/کد نقش/).fill("CLIENT");
  await roleForm.locator('input[type="checkbox"]').check();
  await roleForm.getByRole("button", { name: "افزودن نقش" }).click();
  await expect(partyCard.getByText(/CLIENT.*اصلی/)).toBeVisible();

  // ثبت مخاطب اصلی
  const contactForm = partyCard.locator("form").nth(1);
  await contactForm.getByPlaceholder("نام مخاطب").fill(contactName);
  await contactForm.getByPlaceholder("سمت").fill("مدیر پروژه");
  await contactForm.getByPlaceholder("تلفن").fill("09120000000");
  await contactForm.getByPlaceholder("ایمیل").fill(`e2e-${suffix}@example.com`);
  await contactForm.locator('input[type="checkbox"]').check();
  await contactForm.getByRole("button", { name: "افزودن مخاطب" }).click();
  await expect(partyCard.getByText(contactName)).toBeVisible();
  await expect(partyCard.getByText(contactName).locator("..")).toContainText(
    "★ مخاطب اصلی",
  );

  // ثبت شناسه خارجی
  await page.getByRole("button", { name: "شناسه‌های خارجی" }).click();
  await page.getByPlaceholder("نوع شناسه").fill("E2E_TEST");
  await page.getByPlaceholder("مقدار شناسه").fill(identifierValue);
  await page.getByPlaceholder("مرجع صادرکننده").fill("E2E Test Authority");
  await page.getByRole("button", { name: "ثبت شناسه" }).click();
  await expect(page.getByText(identifierValue)).toBeVisible();

  // بررسی نهایی داده‌های ذخیره‌شده از API
  const projectResponse = await request.get(
    `${BASE_URL}/api/v1/projects?skip=0&limit=100`,
  );
  expect(projectResponse.status()).toBe(200);
  const projectData = await projectResponse.json();
  const projects = Array.isArray(projectData) ? projectData : projectData.items;
  const createdProject = projects.find(
    (item: { name: string }) => item.name === projectName,
  );
  expect(createdProject).toBeTruthy();

  const projectId = createdProject.id;
  const partiesResponse = await request.get(
    `${BASE_URL}/api/v1/projects/${projectId}/parties`,
  );
  expect(partiesResponse.status()).toBe(200);
  const parties = await partiesResponse.json();
  const createdParty = parties.find(
    (item: { name: string }) => item.name === partyName,
  );
  expect(createdParty).toBeTruthy();

  const [rolesResponse, contactsResponse, identifiersResponse] =
    await Promise.all([
      request.get(
        `${BASE_URL}/api/v1/projects/${projectId}/parties/${createdParty.id}/roles`,
      ),
      request.get(
        `${BASE_URL}/api/v1/projects/${projectId}/parties/${createdParty.id}/contacts`,
      ),
      request.get(`${BASE_URL}/api/v1/projects/${projectId}/identifiers`),
    ]);

  expect(rolesResponse.status()).toBe(200);
  expect(contactsResponse.status()).toBe(200);
  expect(identifiersResponse.status()).toBe(200);

  const roles = await rolesResponse.json();
  const contacts = await contactsResponse.json();
  const identifiers = await identifiersResponse.json();

  expect(roles).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ role_code: "CLIENT", is_primary: true }),
    ]),
  );
  expect(contacts).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ full_name: contactName, is_primary: true }),
    ]),
  );
  expect(identifiers).toEqual(
    expect.arrayContaining([
      expect.objectContaining({
        identifier_type: "E2E_TEST",
        identifier_value: identifierValue,
        issuing_authority: "E2E Test Authority",
      }),
    ]),
  );
});
