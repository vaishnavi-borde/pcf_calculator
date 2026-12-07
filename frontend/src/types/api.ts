export type WorkflowStatus = 
  | "IDENTIFY_PRODUCT"
  | "WAITING_FOR_SCOPE"
  | "WAITING_FOR_LIFECYCLE_CONFIRMATION"
  | "WAITING_FOR_DATA"
  | "WAITING_FOR_SECONDARY_ACCEPTANCE"
  | "WAITING_FOR_PROXY_ACCEPTANCE"
  | "VALIDATING"
  | "CALCULATING"
  | "HOTSPOT_ANALYSIS"
  | "GENERATE_REPORT"
  | "COMPLETE";

export interface APIResponseBase {
  calculation_id: string;
  status: WorkflowStatus;
  product?: string;
  product_category?: string;
  current_question?: string;
}

export interface ScopeOptions {
  functional_units: string[];
  boundaries: string[];
}

export interface WaitingForScopeResponse extends APIResponseBase {
  required_action: "SELECT_SCOPE";
  available_options: ScopeOptions;
}

export interface LifecycleStageItem {
  id: string;
  name: string;
  order: number;
}

export interface WaitingForLifecycleResponse extends APIResponseBase {
  required_action: "CONFIRM_LIFECYCLE";
  proposed_stages: LifecycleStageItem[];
}

export interface DataRequirement {
  parameter: string;
  activity_type: string;
  required_quantity: boolean;
  unit: string;
}

export interface WaitingForDataResponse extends APIResponseBase {
  required_action: "PROVIDE_DATA";
  stage_id: string;
  stage_name: string;
  requirement: DataRequirement;
}

export interface CandidateData {
  value: number;
  unit: string;
  source: string;
  dataset: string;
  dataset_version?: string;
  geography?: string;
  quality?: string;
  provenance?: string;
  basis?: string;
}

export interface WaitingForSecondaryResponse extends APIResponseBase {
  required_action: "ACCEPT_SECONDARY";
  stage_id: string;
  parameter: string;
  candidate: CandidateData;
}

export interface WaitingForProxyResponse extends APIResponseBase {
  required_action: "ACCEPT_PROXY";
  stage_id: string;
  parameter: string;
  candidate: CandidateData;
}

export interface ValidationResponse extends APIResponseBase {
  required_action: "VALIDATION_FAILED";
  error_message: string;
}

export interface CalculationResult extends APIResponseBase {
  calculation: {
    id: string;
    product?: string;
    product_category?: string;
    status: string;
    created_at?: string;
    completed_at?: string;
  };
  functional_unit: {
    quantity: number;
    unit: string;
    name?: string;
  };
  system_boundary: {
    name: string;
  };
  total_pcf: {
    value: number;
    unit: string;
  };
  lifecycle_results: {
    stage_id: string;
    stage_name: string;
    emissions: number;
    unit: string;
    contribution_percentage: number;
  }[];
  data_quality: {
    primary_count: number;
    secondary_count: number;
    proxy_count: number;
  };
  traceability: {
    stage: string;
    activity: string;
    quantity: number;
    unit: string;
    data_type: string;
    emission_factor?: {
      value: number;
      unit: string;
      dataset?: string;
      dataset_version?: string;
      publication_year?: string;
      validity_period?: string;
      methodology?: string;
      geography?: string;
      data_quality?: string;
      provenance?: string;
    };
    emission_result: number;
  }[];
  assumptions: string[];
  limitations: string[];
}

// Discriminated union for general Calculation state responses
export type CalculationState =
  | WaitingForScopeResponse
  | WaitingForLifecycleResponse
  | WaitingForDataResponse
  | WaitingForSecondaryResponse
  | WaitingForProxyResponse
  | ValidationResponse
  | CalculationResult
  | APIResponseBase; // Fallback for other states

export interface APIError {
  detail: string;
}
