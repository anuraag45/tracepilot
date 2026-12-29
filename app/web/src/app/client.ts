export type Case = {
  id: string; name: string; system: string; source: "benchmark" | "upload";
  fault: string | null; modality: string[]; injection: number;
};
export type Evidence = {
  id: string; service: string; kind: "metric" | "logs" | "traces";
  name?: string; anomaly_onset?: number | null; anomaly_score?: number; median_delta?: number;
  peak_direction?: string; error_count_delta?: number; error_templates?: string[];
  upstream?: string[]; downstream?: string[]; error_rate_delta?: number; median_latency_delta_ms?: number;
};
export type Result = {
  id: string; state: "queued" | "running" | "failed" | "completed"; case: Case;
  mode: string | null; fallback: string | null; report_ready: boolean;
  timeline: {metric: string | null; injection: number; points: {time: number; value: number}[]} | null;
  topology: {source: string; target: string}[] | null;
  ranking: {rank: number; service: string; baseline_rank: number; reason: string | null;
            confidence: number | null; evidence_refs: string[]}[];
  evidence: Evidence[];
};
export type Metrics = {
  n?: number; top1: number; top3: number; avg5: number;
  candidate_recall_at5?: number; conditional_top1?: number | null; conditional_top3?: number | null;
};

export const labels: Record<string, string> = {
  invalid_archive: "The ZIP could not be read. Check that it contains one RCAEval case.",
  archive_requires_one_case: "Include one metrics file and an inject_time.txt file.",
  upload_too_large: "This ZIP exceeds the configured upload limit.",
  unsafe_archive_path: "The ZIP contains an unsafe path or a protected entry.",
  rate_limited: "Too many requests. Wait a minute before trying again.",
  queue_unavailable: "The investigation queue is unavailable. Try again after the stack is healthy.",
  expected_zip_body: "Upload a .zip file.",
  archive_expansion_limit: "The ZIP is empty or expands beyond the allowed size or file count (20 files).",
  unexpected_archive_entry: "The ZIP contains a file that is not part of an RCAEval case, or repeats a file name.",
  duplicate_signal_format: "Include logs or traces in one format only, not both CSV and Parquet.",
  invalid_injection_timestamp: "inject_time.txt must contain one Unix timestamp in seconds.",
  invalid_metrics_shape: "The metrics file needs a time column, at least one metric column, and 2 to 20,000 rows.",
  invalid_metric_timestamps: "Metric times must be unique numbers, and the injection time must fall inside them.",
  invalid_logs_schema: "logs must have timestamp, container_name and message columns.",
  invalid_traces_schema: "traces must have traceID, spanID, parentSpanID, serviceName, startTime, duration and statusCode columns.",
  parquet_expansion_limit: "A Parquet file in the ZIP is larger than the allowed expanded size.",
  invalid_case_name: "The case name must be 1 to 100 printable characters.",
  investigation_not_found: "This investigation does not exist or has expired.",
  case_not_found: "This case does not exist.",
  no_rankable_metrics: "No metric changed between the periods before and after the injection, so no service could be ranked.",
};

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch("/backend" + path, { ...init, cache: "no-store" });
  const payload = await response.json();
  if (!response.ok) throw new Error(labels[payload.error?.code] ?? "The workspace could not complete the request.");
  return payload as T;
}

export function percent(value: number | null | undefined) {
  return value == null ? "Unavailable" : new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 2 }).format(value);
}
