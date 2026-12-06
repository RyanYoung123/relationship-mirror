export type Confidence = "high" | "medium" | "low";

export type RelationshipType =
  | "romantic"
  | "family"
  | "work"
  | "friend"
  | "stranger"
  | "unknown";

export type RelationshipInputType = RelationshipType | "other";

export type AnchorStatus =
  | "matched"
  | "no_match"
  | "needs_relationship"
  | "error";

export type AnchorTopic =
  | "romantic"
  | "family"
  | "work"
  | "friend"
  | "stranger"
  | "general"
  | "friend_debt"
  | "work_credit";

export interface RelationshipContextInput {
  relationship_type: RelationshipInputType | null;
  relationship_subject?: string | null;
}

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

export interface AnchorIndex {
  author_name: string;
  question_title: string;
  answer_url: string;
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
  relationship_type?: RelationshipInputType | null;
  relationship_subject?: string | null;
}

export interface IntakeValidateRequest {
  facts: string;
  thoughts: string;
  relationship_type?: RelationshipInputType | null;
  relationship_subject?: string | null;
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
  anchor_keywords: string[];
  used_keyword?: string | null;
  anchor_status?: AnchorStatus;
  anchor_topic?: AnchorTopic | null;
  anchor_indexes: AnchorIndex[];
  boundary_notice: string;
}

export interface AnchorRematchRequest extends RelationshipContextInput {
  analysis_id: string;
  facts: Fact[];
  perspectives: Perspective[];
}

export interface AnchorRematchResponse {
  anchor_status: AnchorStatus;
  anchor_topic?: AnchorTopic | null;
  used_keyword: string | null;
  anchor_keywords: string[];
  anchor_indexes: AnchorIndex[];
  message?: string | null;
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

export interface NeedsRelationshipResponse {
  status: "needs_relationship";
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
  | StopLossResponse
  | NeedsRelationshipResponse;

export type IntakeValidateResponse =
  | IntakeOkResponse
  | NeedsRevisionResponse
  | EmptyFactsResponse
  | CrisisResponse
  | NeedsRelationshipResponse;
