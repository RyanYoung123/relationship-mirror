import type {
  AnalyzeRequest,
  AnalyzeResponse,
  AnchorRematchRequest,
  AnchorRematchResponse,
  ErrorResponse,
  IntakeValidateRequest,
  IntakeValidateResponse,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

export class ApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(message: string, status: number, retryable: boolean) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError("网络连接失败，请检查网络后重试。", 0, true);
  }

  if (!response.ok) {
    if (response.status === 502) {
      const payload = (await response
        .json()
        .catch(() => null)) as ErrorResponse | null;
      throw new ApiError(
        payload?.message ?? "分析暂时失败，请重试。",
        502,
        payload?.retryable ?? true,
      );
    }
    if (response.status === 422) {
      throw new ApiError("输入不合法，请检查字段与长度。", 422, false);
    }
    throw new ApiError("请求失败，请稍后重试。", response.status, true);
  }

  return (await response.json()) as T;
}

export function validateIntake(
  input: IntakeValidateRequest,
): Promise<IntakeValidateResponse> {
  return postJson<IntakeValidateResponse>("/api/intake/validate", input);
}

export function analyze(input: AnalyzeRequest): Promise<AnalyzeResponse> {
  return postJson<AnalyzeResponse>("/api/analyses", input);
}

export function rematchAnchors(
  input: AnchorRematchRequest,
): Promise<AnchorRematchResponse> {
  return postJson<AnchorRematchResponse>("/api/anchors/rematch", input);
}
