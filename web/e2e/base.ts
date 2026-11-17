import { expect, test as base } from "@playwright/test";

/**
 * Shared e2e fixture.
 *
 * SplashScreen plays once per session. Existing specs are not about the
 * splash, so mark it as already seen before each page navigation. The
 * dedicated splash spec imports `test` from @playwright/test directly.
 */
export const test = base.extend({
  page: async ({ page }, use) => {
    await page.addInitScript(() => {
      try {
        window.sessionStorage.setItem("mirror:splash-seen", "1");
      } catch {
        // Opaque origins (about:blank) may not expose sessionStorage.
      }
    });
    await use(page);
  },
});

export { expect };
export type { Locator } from "@playwright/test";
