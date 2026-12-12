<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { Plus, DocumentChecked } from '@element-plus/icons-vue'
import { apiRequest } from '@/api/http'
import { states, date, type Task, type Metric, type Stats } from '@/api/evaluation'
import LaunchDialog from './LaunchDialog.vue'
const rows = ref<Task[]>([]),
  selected = ref<Task[]>([]),
  launch = ref<InstanceType<typeof LaunchDialog>>(),
  loading = ref(true)
type Comparison = {
  left: Stats
  right: Stats
  excluded: number[]
  metrics: Metric[]
  changes: { question: string; before: string; after: string; old: number; new: number; delta: number }[]
}
const comparison = ref<Comparison>(),
  baseline = ref(''),
  candidate = ref('')
let timer: number
async function load() {
  try {
    rows.value = await apiRequest('/evaluations')
  } finally {
    loading.value = false
  }
}
onMounted(async () => {
  timer = window.setInterval(() => {
    if (rows.value.some((t) => t.status === 'running')) void load().catch(() => clearInterval(timer))
  }, 2500)
  await load()
})
onUnmounted(() => clearInterval(timer))
async function stop(id: number) {
  await apiRequest(`/evaluations/${id}/stop`, { method: 'POST' })
  await load()
}
async function compare() {
  const [a, b] = selected.value
  baseline.value = a.name
  candidate.value = b.name
  comparison.value = await apiRequest(`/evaluations/${a.id}/compare/${b.id}`)
}
</script>
<template>
  <div class="bar">
    <h1>评测任务</h1>
    <div class="actions">
      <el-button :disabled="selected.length !== 2" @click="compare">
        对比任务（{{ selected.length }}/2）
      </el-button>
      <el-button type="primary" :icon="Plus" @click="launch?.open()">新建评测</el-button>
    </div>
  </div>
  <div class="card" v-loading="loading">
    <div v-if="!rows.length && !loading" class="empty">
      <el-icon><DocumentChecked /></el-icon>
      <h2>还没有评测任务</h2>
      <p class="muted">选择一个已导入的数据集，开始首次评测。</p>
      <router-link to="/datasets">前往数据集</router-link>
    </div>
    <el-table v-else :data="rows" row-key="id" @selection-change="(v: Task[]) => (selected = v)">
      <el-table-column
        type="selection"
        reserve-selection
        :selectable="(r: Task) => r.status !== 'running'"
        width="55"
      />
      <el-table-column label="任务名称" min-width="210">
        <template #default="{ row }">
          <router-link :to="`/reports/${row.id}`">{{ row.name }}</router-link>
          <div class="muted">{{ row.dataset_name }}</div>
        </template>
      </el-table-column>
      <el-table-column label="评分模型" prop="model" min-width="150" />
      <el-table-column label="状态" min-width="160">
        <template #default="{ row }">
          <span :class="row.status">{{ states[row.status] }}</span>
          <small>{{ row.done }} / {{ row.total }}</small>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="195">
        <template #default="{ row }">{{ date(row.created) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="170" fixed="right">
        <template #default="{ row }">
          <router-link :to="`/reports/${row.id}`">查看报告</router-link>
          <el-popconfirm
            v-if="row.status === 'running'"
            title="停止任务并保留已完成结果？"
            @confirm="stop(row.id)"
          >
            <template #reference><el-button link type="danger">停止</el-button></template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>
  </div>
  <LaunchDialog ref="launch" />
  <el-dialog :model-value="!!comparison" title="任务对比" width="940px" @close="comparison = undefined">
    <div v-if="comparison" class="stack">
      <h3>{{ baseline }} → {{ candidate }}</h3>
      <p>
        成功匹配
        {{ comparison.changes.length }} 条。因编号冲突、参考信息变化或无有效分数等原因，两个任务分别排除
        {{ comparison.excluded.join('、') }} 条。
      </p>
      <div
        v-for="m in [{ code: 'overall', name: '综合得分' }, ...comparison.metrics]"
        :key="m.code"
        class="bar"
      >
        <span>{{ m.name }}</span>
        <strong>
          {{ comparison.left[m.code].value ?? '—' }} → {{ comparison.right[m.code].value ?? '—' }}
        </strong>
      </div>
      <el-table :data="comparison.changes" max-height="390">
        <el-table-column prop="question" label="问题" />
        <el-table-column prop="before" label="原回答" />
        <el-table-column prop="after" label="新回答" />
        <el-table-column label="得分变化" width="165">
          <template #default="{ row }">
            <span :class="row.delta < 0 ? 'bad' : ''">
              {{ row.old }} → {{ row.new }} ({{ row.delta > 0 ? '+' : '' }}{{ row.delta }})
            </span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </el-dialog>
</template>
