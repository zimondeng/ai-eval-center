<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { providersApi } from '@/api/endpoints'
import type { DecisionProviderRecord, ProviderUpsertPayload } from '@/api/types'
const models = ref<DecisionProviderRecord[]>([]),
  source = ref<DecisionProviderRecord>(),
  form = ref<ProviderUpsertPayload>(),
  visible = ref(false),
  busy = ref(false)
async function load() {
  models.value = await providersApi.list()
}
onMounted(load)
function edit(m?: DecisionProviderRecord) {
  source.value = m
  form.value = {
    provider_code: m?.provider_code || 'model_' + crypto.getRandomValues(new Uint32Array(2)).join(''),
    provider_name: m?.provider_name || '',
    provider_kind: m?.provider_kind || 'OPENAI_COMPATIBLE',
    endpoint_url: m?.endpoint_url || '',
    default_model: m?.default_model || '',
    is_default: m?.is_default ?? false,
    auth_type: m?.auth_type || 'NONE',
    api_key_env_name: m?.api_key_env_name,
  }
  visible.value = true
}
async function save() {
  const data = form.value
  if (!data) return
  busy.value = true
  try {
    if (source.value) await providersApi.update(data.provider_code, data)
    else await providersApi.upsert(data)
    visible.value = false
    await load()
  } finally {
    busy.value = false
  }
}
async function setDefault(code: string) {
  await providersApi.update(code, { is_default: true })
  await load()
}
</script>
<template>
  <div class="bar">
    <h1>系统设置</h1>
    <el-button type="primary" :icon="Plus" @click="edit()">添加评分模型</el-button>
  </div>
  <div class="card">
    <div class="toolbar"><h2>评分模型</h2></div>
    <el-table :data="models">
      <el-table-column label="名称" min-width="230">
        <template #default="{ row }">
          {{ row.provider_name }}
          <el-tag v-if="row.is_default" size="small">默认</el-tag>
          <small v-if="row.status !== 'ACTIVE'">已停用</small>
        </template>
      </el-table-column>
      <el-table-column label="模型" prop="default_model" min-width="174" />
      <el-table-column label="评分方式" min-width="150">
        <template #default="{ row }">
          {{ row.provider_kind === 'OPENAI_COMPATIBLE' ? '通用大模型' : 'System One' }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="178" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="edit(row)">编辑</el-button>
          <el-button
            v-if="!row.is_default && row.status === 'ACTIVE'"
            link
            @click="setDefault(row.provider_code)"
          >
            设为默认
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
  <el-dialog
    v-model="visible"
    width="520px"
    :title="source ? '编辑评分模型' : '添加评分模型'"
    destroy-on-close
    @closed="form = undefined"
  >
    <el-form v-if="form" label-position="top" @submit.prevent>
      <el-form-item label="显示名称">
        <el-input v-model="form.provider_name" maxlength="128" />
      </el-form-item>
      <el-form-item label="评分方式">
        <el-select v-model="form.provider_kind">
          <el-option label="通用大模型 · OpenAI 兼容" value="OPENAI_COMPATIBLE" />
          <el-option label="System One · 本地 Ollama" value="OLLAMA_LOCAL" />
          <el-option label="System One · 中转服务" value="DECISION_RELAY" />
          <el-option label="System One · TypeSafe" value="TYPESAFE_OFFICIAL" />
        </el-select>
      </el-form-item>
      <el-form-item label="完整接口地址">
        <el-input
          v-model="form.endpoint_url"
          :placeholder="
            form.provider_kind === 'OPENAI_COMPATIBLE'
              ? 'https://…/v1/chat/completions'
              : 'http://…/v1/systemone'
          "
        />
      </el-form-item>
      <el-form-item label="模型名称"><el-input v-model="form.default_model" /></el-form-item>
      <el-form-item label="鉴权方式">
        <el-radio-group v-model="form.auth_type">
          <el-radio value="NONE">无需密钥</el-radio>
          <el-radio value="BEARER">API 密钥</el-radio>
          <el-radio value="ENV_REF">环境变量</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item v-if="form.auth_type === 'BEARER'" label="API 密钥">
        <el-input
          v-model="form.api_key_plain"
          type="password"
          autocomplete="new-password"
          :placeholder="
            source?.has_api_key && source.endpoint_url === form.endpoint_url
              ? '留空保留原密钥'
              : '请输入密钥'
          "
        />
      </el-form-item>
      <el-form-item v-if="form.auth_type === 'ENV_REF'" label="环境变量名">
        <el-input v-model="form.api_key_env_name" />
      </el-form-item>
      <el-checkbox v-model="form.is_default">设为默认评分模型</el-checkbox>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        :loading="busy"
        :disabled="
          !form?.provider_name.trim() ||
          !form.endpoint_url.trim() ||
          !form.default_model.trim() ||
          (form.auth_type === 'ENV_REF' && !form.api_key_env_name?.trim()) ||
          (form.auth_type === 'BEARER' &&
            !form.api_key_plain?.trim() &&
            (!source?.has_api_key || source.endpoint_url !== form.endpoint_url))
        "
        @click="save"
      >
        保存
      </el-button>
    </template>
  </el-dialog>
</template>
