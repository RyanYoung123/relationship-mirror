export type Confidence = "high" | "medium" | "low";
export type LicenseStatus = "licensed" | "unlicensed" | "pending";

export interface FlaggedTerm {
  term: string;
  start: number;
  end: number;
  hint: string;
}

export interface Fact {
  id: string;
  fact: string;
}

export interface Perspective {
  id: string;
  text: string;
  evidence_ids: string[];
  confidence: Confidence;
  unsupported: boolean;
  scene_tags: string[];
  boundary_notice: string;
}

export interface ActionUnit {
  type: "question" | "behavior" | "boundary_redirect";
  text: string;
  evidence_ids: string[];
}

export interface AnchorCard {
  id: string;
  excerpt: string;
  author: string;
  source_url: string;
  published_at: string;
  upvotes: number;
  license_status: LicenseStatus;
  scene_tags: string[];
  consultation_open: boolean;
  is_consult_open?: boolean;
  consult_url?: string;
}

export interface AnchorMatch {
  perspective_id: string;
  anchor: AnchorCard;
}

export interface Hotline {
  name: string;
  phone: string;
  note: string;
}

export interface AnalyzeRequest {
  facts: string;
  thoughts: string;
  followup?: string | null;
}

export interface IntakeValidateRequest {
  facts: string;
  thoughts: string;
}

export interface IntakeOkResponse {
  status: "ok";
}

export interface OkResponse {
  status: "ok";
  analysis_id: string;
  facts: Fact[];
  perspectives: Perspective[];
  action: ActionUnit;
  anchors: AnchorMatch[];
  boundary_notice: string;
}

export interface NeedsRevisionResponse {
  status: "needs_revision";
  code: "inference_in_facts";
  message: string;
  flagged_terms: FlaggedTerm[];
}

export interface EmptyFactsResponse {
  status: "empty_facts";
  message: string;
}

export interface CrisisResponse {
  status: "crisis";
  message: string;
  hotlines: Hotline[];
}

export interface StopLossResponse {
  status: "stop_loss";
  message: string;
  previous_action: string;
}

export interface ErrorResponse {
  status: "error";
  code: string;
  message: string;
  retryable: boolean;
}

export type AnalyzeResponse =
  | OkResponse
  | NeedsRevisionResponse
  | EmptyFactsResponse
  | CrisisResponse
  | StopLossResponse;

export type IntakeValidateResponse =
  | IntakeOkResponse
  | NeedsRevisionResponse
  | EmptyFactsResponse
  | CrisisResponse;
