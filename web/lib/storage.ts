import type { OkResponse } from "./types";

const STORAGE_KEY = "mirror:last-result";
const SPLASH_KEY = "mirror:splash-seen";

export function saveResult(result: OkResponse): void {
  if (typeof window === "undefined") {
    return;
  }
  window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(result));
}

export function loadResult(): OkResponse | null {
  if (typeof window === "undefined") {
    return null;
  }
  const raw = window.sessionStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return null;
  }
  try {
    return JSON.parse(raw) as OkResponse;
  } catch {
    window.sessionStorage.removeItem(STORAGE_KEY);
    return null;
  }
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
