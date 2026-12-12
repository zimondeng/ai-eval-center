<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { apiRequest } from '@/api/http'
import { providersApi } from '@/api/endpoints'
import { labels, type Metric, type Dataset, type Task } from '@/api/evaluation'
import type { DecisionProviderRecord } from '@/api/types'
const router = useRouter(),
  visible = ref(false),
  busy = ref(false),
  datasets = ref<Dataset[]>([]),
  metrics = ref<Metric[]>([]),
  models = ref<DecisionProviderRecord[]>([])
const datasetId = ref<number>(),
  provider = ref(''),
  name = ref(''),
  weights = ref<Record<string, number>>({}),
  selected = ref<string[]>([]),
  threshold = ref(80),
  limit = ref<number>()
const ds = computed(() => datasets.value.find((d) => d.id === datasetId.value))
const useModel = computed(() =>
  metrics.value.some((m) => selected.value.includes(m.code) && m.kind === 'model'),
)
function missing(m: Metric) {
  return m.needs
    .filter((k) => !ds.value?.[k])
    .map((k) => labels[k])
    .join('、')
}
function change() {
  name.value = ds.value ? ds.value.name.slice(0, 112) + ' · 质量评测' : ''
  selected.value = metrics.value.filter((m) => m.builtin && !missing(m)).map((m) => m.code)
  weights.value = Object.fromEntries(metrics.value.map((m) => [m.code, 1]))
  limit.value = undefined
  threshold.value = 80
}
async function open(id?: number) {
  ;[datasets.value, metrics.value, models.value] = await Promise.all([
    apiRequest<Dataset[]>('/imports'),
    apiRequest<Metric[]>('/metrics'),
    providersApi.list('ACTIVE'),
  ])
  datasetId.value = id ?? datasets.value.find((d) => d.count)?.id
  provider.value = models.value.find((m) => m.is_default)?.provider_code || ''
  change()
  visible.value = true
}
defineExpose({ open })
async function submit() {
  busy.value = true
  try {
    const t = await apiRequest<Task>('/evaluations', {
      method: 'POST',
      body: {
        name: name.value,
        dataset_id: datasetId.value,
        provider: provider.value,
        threshold: threshold.value,
        limit: limit.value,
        weights: Object.fromEntries(selected.value.map((k) => [k, weights.value[k]])),
      },
    })
    visible.value = false
    await router.push('/reports/' + t.id)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <el-dialog v-model="visible" title="新建评测任务" width="610px" destroy-on-close>
    <el-form label-position="top">
      <el-form-item label="任务名称"><el-input v-model="name" maxlength="128" /></el-form-item>
      <el-form-item label="数据集">
        <el-select v-model="datasetId" filterable @change="change">
          <el-option
            v-for="d in datasets"
            :key="d.id"
            :value="d.id"
            :label="`${d.name}（${d.count} 条）`"
            :disabled="!d.count"
          />
        </el-select>
        <router-link v-if="!ds" to="/datasets">请先导入样本</router-link>
      </el-form-item>
      <el-form-item label="评测指标">
        <el-checkbox-group class="grid" style="width: 100%" v-model="selected">
          <el-checkbox
            v-for="m in metrics"
            :key="m.code"
            :value="m.code"
            :disabled="!!missing(m)"
            :title="m.instructions"
          >
            {{ m.name }}
            <small v-if="missing(m)">缺少{{ missing(m) }}</small>
          </el-checkbox>
        </el-checkbox-group>
      </el-form-item>
      <el-form-item v-if="useModel" label="评分模型">
        <el-select v-model="provider" placeholder="选择模型">
          <el-option
            v-for="m in models"
            :key="m.provider_code"
            :value="m.provider_code"
            :label="`${m.provider_name} · ${m.default_model}`"
          />
        </el-select>
        <router-link v-if="!provider" to="/settings">配置评分模型</router-link>
      </el-form-item>
      <el-collapse>
        <el-collapse-item title="高级设置">
          <div class="grid">
            <el-form-item label="及格分数">
              <el-input-number v-model="threshold" :min="0" :max="100" :precision="0" />
            </el-form-item>
            <el-form-item label="抽样数量">
              <el-input-number
                v-model="limit"
                :min="1"
                :max="ds?.count"
                :precision="0"
                placeholder="全部"
              />
            </el-form-item>
            <el-form-item
              v-for="m in metrics.filter((m) => selected.includes(m.code))"
              :key="m.code"
              :label="m.name + '权重'"
            >
              <el-input-number v-model="weights[m.code]" :min="0.01" :max="10000" />
            </el-form-item>
          </div>
        </el-collapse-item>
      </el-collapse>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        :loading="busy"
        :disabled="!ds?.count || !name.trim() || !selected.length || (useModel && !provider)"
        @click="submit"
      >
        开始评测
      </el-button>
    </template>
  </el-dialog>
</template>
