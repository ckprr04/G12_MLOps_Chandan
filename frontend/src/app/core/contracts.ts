export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
    correlation_id: string;
  };
}

export interface ModelSummary {
  id: string;
  slug: string;
  name: string;
  owner: string;
  tags: string[];
  latest_version: string | null;
  production_version: string | null;
  monitoring_status: string;
  updated_at: string;
}

export interface PaginatedModels {
  items: ModelSummary[];
  page: number;
  page_size: number;
  total: number;
}

export interface ModelDetail {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  owner: string;
  tags: string[];
}

export interface Version {
  id: string;
  version: string;
  framework: string;
  algorithm: string;
  artifact_uri: string;
  artifact_digest: string | null;
  training_data_reference: string | null;
  runtime_type: string;
  validation_status: string;
  approval_status: string;
  lifecycle_stage: string;
  allowed_actions: string[];
}

export interface VersionComparison {
  model_id: string;
  left: Version;
  right: Version;
  changes: Record<string, { left: unknown; right: unknown }>;
}

export interface DeploymentEvent {
  id: string;
  event_type: string;
  previous_status: string | null;
  new_status: string | null;
  actor_id: string;
  correlation_id: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface DeploymentAttempt {
  id: string;
  attempt_number: number;
  status: string;
  error_code: string | null;
  error_message: string | null;
  retryable: boolean;
  started_at: string;
  completed_at: string | null;
}

export interface Deployment {
  id: string;
  model_slug: string;
  version: string;
  environment: string;
  operation: string;
  status: string;
  failure_class: string | null;
  failure_code: string | null;
  failure_message: string | null;
  retryable: boolean;
  correlation_id: string;
  created_at: string;
  completed_at: string | null;
  attempts: DeploymentAttempt[];
  events: DeploymentEvent[];
  allowed_actions: string[];
}

export interface PaginatedDeployments {
  items: Deployment[];
  page: number;
  page_size: number;
  total: number;
}

export interface MetricPoint {
  timestamp: string;
  version: string;
  environment: string;
  latency_ms: number;
  throughput_rpm: number;
  error_rate: number;
  quality_score: number;
  drift_score: number;
  availability: number;
  last_successful_inference_at: string | null;
}

export interface MonitoringSummary {
  model_id: string;
  environment: string;
  status: string;
  latest: MetricPoint | null;
  reasons: string[];
  thresholds: Record<string, number>;
}
