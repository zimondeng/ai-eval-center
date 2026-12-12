<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { apiRequest } from '@/api/http'
import { providersApi } from '@/api/endpoints'
import { kinds, labels, type Metric, type Definition, type Result } from '@/api/evaluation'
import type { DecisionProviderRecord } from '@/api/types'
const items = ref<Metric[]>([]),
  models = ref<DecisionProviderRecord[]>([]),
  source = ref<Metric>(),
  history = ref<Metric[]>([])
const visible = ref(false),
  busy = ref(false),
  levels = ref(''),
  trial = ref(false),
  provider = ref(''),
  result = ref<Result>()
const form = ref<Definition>({ name: '', kind: 'model', instructions: '', criteria: [], needs: [] })
const sample = ref({ question: '', answer: '', reference: '', context: '' })
watch(
  [sample, form, levels, provider],
  () => {
    result.value = undefined
  },
  { deep: true },
)
const needs = computed(() =>
  form.value.kind === 'exact'
    ? (['reference'] as const)
    : form.value.kind === 'model'
      ? form.value.needs
      : [],
)
const disabled = computed(
  () => !form.value.name.trim() || (form.value.kind !== 'exact' && !form.value.instructions.trim()),
)
async function load() {
  items.value = await apiRequest('/metrics')
}
onMounted(load)
function edit(m?: Metric, copy = false) {
  source.value = copy ? undefined : m
  trial.value = false
  result.value = undefined
  sample.value = { question: '', answer: '', reference: '', context: '' }
  form.value = {
    name: m ? m.name + (copy ? ' 副本' : '') : '',
    kind: m?.kind || 'model',
    instructions: m?.instructions || '',
    needs: [...(m?.needs || [])],
    criteria: [],
  }
  levels.value = m?.criteria.join('\n') || ''
  visible.value = true
}
async function versions(m: Metric) {
  history.value = await apiRequest(`/metrics/${m.code}/versions`)
}
async function showTrial() {
  models.value = await providersApi.list('ACTIVE')
  provider.value = models.value.find((p) => p.is_default)?.provider_code || ''
  trial.value = true
}
async function submit(test: boolean) {
  busy.value = true
  result.value = undefined
  const m = source.value
  const body = {
    ...form.value,
    instructions: form.value.kind === 'exact' ? '' : form.value.instructions,
    needs: needs.value,
    criteria:
      form.value.kind === 'model'
        ? levels.value
            .split('\n')
            .map((l) => l.trim())
            .filter(Boolean)
        : [],
  }
  try {
    if (test)
      result.value = await apiRequest<Result>('/metrics/trial', {
        method: 'POST',
        body: { metric: body, sample: sample.value, provider: provider.value },
      })
    else {
      await apiRequest('/metrics', {
        method: 'POST',
        body,
        query: m ? { code: m.code, version: m.version } : undefined,
      })
      visible.value = false
      await load()
      ElMessage.success('指标已保存')
    }
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="bar">
    <h1>评测指标</h1>
    <el-button type="primary" :icon="Plus" @click="edit()">新建指标</el-button>
  </div>
  <div class="card">
    <el-table :data="items">
      <el-table-column label="指标名称" min-width="180">
        <template #default="{ row }">
          <strong>{{ row.name }}</strong>
          <small>{{ row.builtin ? '内置' : 'v' + row.version }}</small>
        </template>
      </el-table-column>
      <el-table-column label="评测方式" min-width="150">
        <template #default="{ row }">{{ kinds[row.kind as keyof typeof kinds] }}</template>
      </el-table-column>
      <el-table-column label="评分标准" prop="instructions" min-width="220" show-overflow-tooltip />
      <el-table-column label="操作" width="214" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="edit(row)">
            {{ row.builtin ? '查看试评' : '编辑' }}
          </el-button>
          <el-button link @click="edit(row, true)">复制</el-button>
          <el-button v-if="!row.builtin" link @click="versions(row)">版本</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
  <el-drawer
    v-model="visible"
    size="560px"
    :title="source?.builtin ? '内置指标' : source ? '编辑指标' : '新建指标'"
    destroy-on-close
  >
    <el-form label-position="top" :disabled="source?.builtin">
      <el-form-item label="指标名称" required>
        <el-input v-model="form.name" maxlength="80" />
      </el-form-item>
      <el-form-item label="评测方式">
        <el-select v-model="form.kind" @change="result = undefined">
          <el-option v-for="(title, k) in kinds" :key="k" :value="k" :label="title" />
        </el-select>
      </el-form-item>
      <el-form-item
        v-if="form.kind !== 'exact'"
        :label="form.kind === 'model' ? '评分标准' : kinds[form.kind]"
        required
      >
        <el-input
          v-model="form.instructions"
          :type="form.kind === 'model' ? 'textarea' : 'text'"
          :rows="4"
          maxlength="4000"
          :placeholder="
            form.kind === 'model' ? '例如：回答是否给出了具体可行的解决步骤？' : '填写规则值'
          "
        />
      </el-form-item>
      <template v-if="form.kind === 'model'">
        <el-form-item label="除问题与实际回答外，还需要">
          <el-checkbox-group v-model="form.needs">
            <el-checkbox value="reference">参考答案</el-checkbox>
            <el-checkbox value="context">参考上下文</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="System One 判别题">
          <el-input
            v-model="levels"
            type="textarea"
            :rows="3"
            placeholder="留空为是非题。使用量表时，从低到高每行填写一个档位，至少两档。"
          />
        </el-form-item>
      </template>
    </el-form>
    <el-form v-if="trial" label-position="top">
      <h2>单条试评</h2>
      <el-form-item v-if="form.kind === 'model'" label="评分模型">
        <el-select v-model="provider">
          <el-option
            v-for="m in models"
            :key="m.provider_code"
            :value="m.provider_code"
            :label="m.provider_name"
          />
        </el-select>
      </el-form-item>
      <el-form-item v-for="k in ['question', 'answer', ...needs] as const" :key="k" :label="labels[k]">
        <el-input v-model="sample[k]" type="textarea" :rows="2" />
      </el-form-item>
      <el-alert
        v-if="result"
        :type="result.score == null ? 'warning' : 'success'"
        :title="
          result.error ||
          (result.score == null
            ? '缺少参考信息'
            : `${result.score} 分 ${result.scores.trial?.reason || ''}`)
        "
        :closable="false"
      />
    </el-form>
    <template #footer>
      <el-button :disabled="busy || disabled" @click="trial ? submit(true) : showTrial()">
        {{ trial ? '执行试评' : '试评一下' }}
      </el-button>
      <el-button
        v-if="!source?.builtin"
        type="primary"
        :loading="busy"
        :disabled="disabled"
        @click="submit(false)"
      >
        保存指标
      </el-button>
    </template>
  </el-drawer>
  <el-dialog :model-value="!!history.length" title="指标版本" width="520px" @close="history = []">
    <div class="stack">
      <div v-for="m in history" :key="m.version">
        <h3>{{ m.name }} · v{{ m.version }}</h3>
        {{ kinds[m.kind] }} · {{ m.instructions }} {{ m.criteria.join(' / ') }}
      </div>
    </div>
  </el-dialog>
</template>
