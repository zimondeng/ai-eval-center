<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Download, Search } from '@element-plus/icons-vue'
import { apiRequest, formatReadableError } from '@/api/http'
import { download, states, type Report, type Result, type Task } from '@/api/evaluation'
const path = '/evaluations/' + useRoute().params.id
const task = ref<Report>(),
  q = ref(''),
  filter = ref(''),
  page = ref(1),
  active = ref<Result>(),
  error = ref(''),
  busy = ref(false)
const rows = computed(
  () =>
    task.value?.rows.filter(
      (r) =>
        (!filter.value || filter.value === r.status) &&
        r.sample.question.toLowerCase().includes(q.value.trim().toLowerCase()),
    ) || [],
)
watch([q, filter], () => (page.value = 1))
let timer: number,
  disposed = false
async function load() {
  clearTimeout(timer)
  try {
    if (task.value?.status === 'running') {
      const progress = await apiRequest<Task>(path + '/progress')
      if (progress.status === 'running') task.value.done = progress.done
      else task.value = await apiRequest(path)
    } else task.value = await apiRequest(path)
    error.value = ''
    if (!disposed && task.value?.status === 'running') timer = window.setTimeout(load, 2000)
  } catch (e) {
    error.value = formatReadableError(e)
  }
}
onMounted(load)
onUnmounted(() => {
  disposed = true
  clearTimeout(timer)
})
async function update(action: string) {
  busy.value = true
  try {
    await apiRequest(path + '/' + action, { method: 'POST' })
    task.value = undefined
    await load()
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <router-link to="/evaluations">← 评测任务</router-link>
  <el-alert v-if="error" :title="error" type="error" :closable="false">
    <el-button link @click="load">刷新</el-button>
  </el-alert>
  <template v-if="task">
    <div class="bar">
      <div>
        <h1>{{ task.name }}</h1>
        <p class="muted">
          {{ task.dataset_name }} · {{ task.model }} · {{ task.threshold }} 分及格 ·
          <span :class="task.status">{{ states[task.status] }}</span>
          {{ task.done }} / {{ task.total }}
        </p>
      </div>
      <div class="actions">
        <el-popconfirm
          v-if="task.status === 'running'"
          title="停止后将保留已完成结果，确定停止？"
          @confirm="update('stop')"
        >
          <template #reference><el-button :disabled="busy">停止评测</el-button></template>
        </el-popconfirm>
        <el-button v-else-if="task.counts.failed" :loading="busy" @click="update('retry')">
          重试失败样本
        </el-button>
        <el-button type="primary" :icon="Download" @click="download(path + '/export', task.name)">
          导出报告
        </el-button>
      </div>
    </div>
    <el-progress
      v-if="task.status === 'running'"
      :percentage="Math.floor((task.done / task.total) * 100)"
    />
    <section v-if="task.status !== 'running'" class="card pad stack">
      <div class="totals">
        <div>
          <small>综合得分</small>
          <b>{{ task.stats.overall.value ?? '—' }}</b>
        </div>
        <div>
          <small>通过率</small>
          <b>{{ task.rate == null ? '—' : task.rate + '%' }}</b>
        </div>
        <div>
          <small>有效样本 / 总数</small>
          <b>{{ task.stats.overall.count }} / {{ task.total }}</b>
        </div>
        <div>
          <small>评测失败</small>
          <b :class="{ bad: task.counts.failed }">{{ task.counts.failed || 0 }}</b>
        </div>
      </div>
      <div v-for="m in task.metrics" :key="m.code" class="measure">
        <span>
          {{ m.name }}
          <small>v{{ m.version }}</small>
        </span>
        <el-progress :percentage="task.stats[m.code].value ?? 0" :show-text="false" :stroke-width="8" />
        <strong>{{ task.stats[m.code].value ?? '—' }}</strong>
        <small>{{ task.stats[m.code].count }} 条</small>
      </div>
    </section>
    <section v-if="task.status !== 'running'" class="card">
      <div class="toolbar">
        <h2>样本明细</h2>
        <div class="actions">
          <el-select v-model="filter" clearable placeholder="全部状态">
            <el-option
              v-for="(n, key) in task.counts"
              :key="key"
              :value="key"
              :label="`${states[key]} (${n})`"
            />
          </el-select>
          <el-input
            v-model="q"
            :prefix-icon="Search"
            style="width: 220px"
            placeholder="搜索问题"
            clearable
          />
        </div>
      </div>
      <el-table :data="rows.slice((page - 1) * 20, page * 20)">
        <el-table-column prop="sample.question" label="问题" min-width="190" show-overflow-tooltip />
        <el-table-column prop="sample.answer" label="实际回答" min-width="200" show-overflow-tooltip />
        <el-table-column label="综合得分" width="126">
          <template #default="{ row }">{{ row.score ?? '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="122">
          <template #default="{ row }">
            <span :class="row.status">{{ states[row.status] }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="active = row">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-model:current-page="page"
        :page-size="20"
        :total="rows.length"
        layout="total,prev,pager,next"
      />
    </section>
    <el-drawer :model-value="!!active" title="评分详情" size="560px" @close="active = undefined">
      <div v-if="active" class="stack read">
        <section>
          <small>问题 {{ active.sample.code }}</small>
          <h3>{{ active.sample.question }}</h3>
        </section>
        <section>
          <small>实际回答</small>
          <p>{{ active.sample.answer }}</p>
        </section>
        <section v-if="active.sample.reference">
          <small>参考答案</small>
          <p>{{ active.sample.reference }}</p>
        </section>
        <section v-if="active.sample.context">
          <small>参考上下文</small>
          <p>{{ active.sample.context }}</p>
        </section>
        <el-alert v-if="active.error" :title="active.error" type="error" :closable="false" />
        <section v-for="m in task.metrics" :key="m.code" class="card pad">
          <div class="bar">
            <strong>{{ m.name }} · 权重 {{ m.weight }}</strong>
            <strong>
              {{
                active.scores[m.code]?.score ??
                (active.status === 'failed' || active.status === 'pending' ? '—' : '不适用')
              }}
            </strong>
          </div>
          <small>{{ m.instructions }}</small>
          <p>{{ active.scores[m.code]?.reason }}</p>
        </section>
      </div>
    </el-drawer>
  </template>
</template>
<style scoped>
.totals {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  border-bottom: 1px solid var(--el-border-color-light);
  padding: 4px 0 20px;
}
.totals b {
  display: block;
  font-size: 28px;
}
.totals div:first-child b {
  color: var(--el-color-primary);
}
.measure {
  display: grid;
  grid-template-columns: minmax(110px, 1fr) 3fr 54px 64px;
  align-items: center;
  gap: 12px;
}
.measure strong,
.measure small {
  text-align: right;
}
@media (max-width: 700px) {
  .totals {
    grid-template-columns: 1fr 1fr;
  }
  .measure {
    grid-template-columns: 1fr 45px 55px;
  }
  .measure .el-progress {
    display: none;
  }
}
</style>
