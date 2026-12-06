import type { OkResponse } from "./types";

const STORAGE_KEY = "mirror:last-result";
const SPLASH_KEY = "mirror:splash-seen";

export function saveResult(result: OkResponse): void {
  if (typeof window === "undefined") {
    return;
  }
  window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(result));
}

export function clearResult(): void {
  if (typeof window === "undefined") {
    return;
  }
  window.sessionStorage.removeItem(STORAGE_KEY);
}

export function clearSplashSeen(): void {
  if (typeof window === "undefined") {
    return;
  }
  window.sessionStorage.removeItem(SPLASH_KEY);
}
