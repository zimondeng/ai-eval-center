export interface ApiEnvelope<T> {
  code: number
  message: string
  request_id: string
  data: T
}

/* ---------------- Auth & API Keys ---------------- */
export interface AdminUserProfile {
  id: number
  uuid: string
  username: string
  display_name: string
  role: string
  is_enabled: boolean
  last_login_at: string | null
  create_time: string | null
  principal_type?: string
  principal_id?: number
  identifier?: string
}

export interface LoginResponseData {
  access_token: string
  token_type: string
  expires_in: number
  user: AdminUserProfile
}

export interface ApiKeyRecord {
  id: number
  uuid: string
  key_name: string
  key_prefix: string
  rate_limit_rpm: number
  status: 'ACTIVE' | 'REVOKED' | string
  expires_at: string | null
  last_used_at: string | null
  created_by: string | null
  create_time: string | null
  update_time: string | null
  api_key_plain?: string
}

export interface ApiKeyCreatePayload {
  key_name: string
  rate_limit_rpm?: number
  expires_in_days?: number | null
}

/* ---------------- Decision Providers ---------------- */
export type ProviderKind = 'OLLAMA_LOCAL' | 'DECISION_RELAY' | 'TYPESAFE_OFFICIAL' | 'OPENAI_COMPATIBLE'
export type ProviderAuthType = 'NONE' | 'BEARER' | 'ENV_REF'
export type ProviderNetworkMode = 'DIRECT' | 'PROXY_FALLBACK' | 'CUSTOM_PROXY'
export type ProviderStatus = 'ACTIVE' | 'DISABLED'

export interface DecisionProviderRecord {
  id: number
  uuid: string
  provider_code: string
  provider_name: string
  provider_kind: ProviderKind
  endpoint_url: string
  models_list_url: string | null
  default_model: string
  auth_type: ProviderAuthType
  api_key_env_name: string | null
  api_key_masked: string | null
  has_api_key: boolean
  network_mode: ProviderNetworkMode
  custom_proxy_url: string | null
  timeout_seconds: number
  max_concurrency: number
  max_questions_per_call: number
  max_options_per_question: number
  waf_strip_code_retry: boolean
  cost_per_1m_input_tokens: number
  extra_options_json: Record<string, unknown> | null
  is_default: boolean
  status: ProviderStatus
  last_health_ok: boolean | null
  last_checked_at: string | null
  created_by: string | null
  create_time: string | null
  update_time: string | null
}

export interface ProviderUpsertPayload {
  provider_code: string
  provider_name: string
  provider_kind: ProviderKind
  endpoint_url: string
  models_list_url?: string | null
  default_model: string
  auth_type?: ProviderAuthType | null
  api_key_plain?: string | null
  api_key_env_name?: string | null
  network_mode?: ProviderNetworkMode | null
  custom_proxy_url?: string | null
  timeout_seconds?: number
  max_concurrency?: number
  max_questions_per_call?: number
  max_options_per_question?: number
  waf_strip_code_retry?: boolean
  cost_per_1m_input_tokens?: number
  extra_options_json?: Record<string, unknown> | null
  is_default?: boolean
  status?: ProviderStatus
}

export type ProviderUpdatePayload = Partial<ProviderUpsertPayload>
