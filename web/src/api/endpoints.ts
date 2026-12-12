import { apiRequest } from './http'
import type {
  AdminUserProfile,
  LoginResponseData,
  ApiKeyRecord,
  ApiKeyCreatePayload,
  DecisionProviderRecord,
  ProviderUpsertPayload,
  ProviderUpdatePayload,
} from './types'

export const authApi = {
  login(username: string, password: string) {
    return apiRequest<LoginResponseData>('/auth/login', {
      method: 'POST',
      body: { username, password },
      skipAuth: true,
    })
  },
  me() {
    return apiRequest<AdminUserProfile>('/auth/me')
  },
  listApiKeys() {
    return apiRequest<ApiKeyRecord[]>('/api-keys')
  },
  createApiKey(payload: ApiKeyCreatePayload) {
    return apiRequest<ApiKeyRecord>('/api-keys', {
      method: 'POST',
      body: payload,
    })
  },
  revokeApiKey(keyId: number) {
    return apiRequest<ApiKeyRecord>(`/api-keys/${keyId}/revoke`, {
      method: 'POST',
    })
  },
}

export const providersApi = {
  list(status?: string) {
    return apiRequest<DecisionProviderRecord[]>('/providers', {
      query: { status },
    })
  },
  upsert(payload: ProviderUpsertPayload) {
    return apiRequest<DecisionProviderRecord>('/providers', {
      method: 'POST',
      body: payload,
    })
  },
  update(providerCode: string, payload: ProviderUpdatePayload) {
    return apiRequest<DecisionProviderRecord>(`/providers/${encodeURIComponent(providerCode)}`, {
      method: 'PUT',
      body: payload,
    })
  },
}
