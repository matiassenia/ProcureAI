export interface Reference {
  document_id: string; page: number; quote: string;
  location?: { char_start: number; char_end: number; bounding_boxes: number[][] } | null;
}
export interface Sourced<T> { value: T; source: Reference | null; origin?: "extracted" | "confirmed" | "manual" }
export interface Offer {
  id: string;
  document_id: string;
  document_sha256: string;
  power: Sourced<string> | null;
  unit: Sourced<string> | null;
  rating: Sourced<string> | null;
  price: Sourced<string> | null;
  currency: Sourced<string> | null;
  delivery_days: Sourced<number> | null;
  warranty_months: Sourced<number> | null;
}

export interface UploadedDocument {
  id: string;
  original_name: string;
  sha256: string;
  size_bytes: number;
  content_type: string;
  storage_backend: "local" | "s3";
  text_status: string;
  error_code: string | null;
  pages?: { number: number; origin: "native" | "ocr"; confidence: number | null; complete: boolean; quality_warnings: string[] }[];
}

export interface AnalysisResult {
  mode: "simulated" | "openai";
  offers: Offer[];
  documents: UploadedDocument[];
  evaluation: Snapshot["evaluation"];
  requirement: Snapshot["requirement"];
  exchange_rates: Snapshot["exchange_rates"];
}

export interface Analysis {
  revision: number;
  review_state: string;
  requisition_id: string | null;
  id: string;
  provider: "simulated" | "openai";
  status: "queued" | "running" | "pending_human_review" | "failed" | "cancelled";
  current_node: string | null;
  result: AnalysisResult | null;
  error: { code: string; message: string; node: string } | null;
  events: { node: string; event: string; at: string }[];
  metrics: {
    outcome?: "started" | "completed" | "failed";
    provider: string; model: string; simulated: boolean; attempt: number; retry: boolean;
    real_calls: number; input_tokens: number | null; output_tokens: number | null;
    latency_ms: number; estimated_cost_usd: string | null; error_code: string | null;
  }[];
  drafts: { offer_id: string; subject: string; body: string; status: "draft_not_sent" }[];
}
export interface OfferResult {
  offer_id: string;
  technical_status: "eligible" | "clarification_required" | "ineligible";
  duplicate_of: string | null;
  normalized_price_usd: string | null;
  comparable: boolean;
  missing_fields: string[];
  reasons: string[];
}
export interface Snapshot {
  id: string;
  created_at: string;
  mode: "fixtures";
  offers: Offer[];
  requirement: { minimum_power: string; unit: string; rating: string; source: Reference };
  exchange_rates: { currency: string; usd_per_unit: string; source: Reference }[];
  evaluation: {
    rules_version: string;
    human_review_required: true;
    results: OfferResult[];
    ranking: string[];
    recommended_offer_id: string | null;
  };
  ai_usage: { calls: 0; tokens: 0; cost_usd: "0.00"; provider: null };
}
