<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { apiRequest } from '@/api/http'
import { labels, download, type Sample } from '@/api/evaluation'
import ImportDialog from './ImportDialog.vue'
import LaunchDialog from '@/views/evaluations/LaunchDialog.vue'
const id = Number(useRoute().params.id),
  path = `/imports/${id}`
const ds = ref<{ name: string; samples: (Sample & { id: number })[] }>(),
  q = ref(''),
  page = ref(1),
  edit = ref<Sample>(),
  current = ref(0),
  confirmed = ref(false)
const importer = ref<InstanceType<typeof ImportDialog>>(),
  launch = ref<InstanceType<typeof LaunchDialog>>()
const rows = computed(
  () =>
    ds.value?.samples.filter((s) =>
      [s.question, s.answer, s.tags, s.code]
        .join(' ')
        .toLowerCase()
        .includes(q.value.trim().toLowerCase()),
    ) || [],
)
watch(q, () => (page.value = 1))
async function load() {
  ds.value = await apiRequest(path)
  page.value = 1
}
onMounted(load)
function show({ id, ...data }: Sample & { id: number }) {
  current.value = id
  edit.value = { ...data, extra: { ...data.extra } }
  confirmed.value = false
}
async function save() {
  await apiRequest(`${path}/${current.value}`, {
    method: 'PUT',
    query: { confirmed: confirmed.value },
    body: edit.value,
  })
  current.value = 0
  await load()
}
async function remove(key: number) {
  await apiRequest(`${path}/${key}`, { method: 'DELETE' })
  await load()
}
</script>
<template>
  <router-link to="/datasets">← 数据集</router-link>
  <template v-if="ds">
    <div class="bar">
      <h1>
        {{ ds.name }}
        <small>{{ ds.samples.length }} 条样本</small>
      </h1>
      <div class="actions">
        <el-button @click="importer?.open()">追加导入</el-button>
        <el-button @click="download(path + '/export', ds.name)">导出</el-button>
        <el-button type="primary" :disabled="!ds.samples.length" @click="launch?.open(id)">
          开始评测
        </el-button>
      </div>
    </div>
    <div class="card">
      <div class="toolbar">
        <el-input
          v-model="q"
          :prefix-icon="Search"
          placeholder="搜索问题、回答、标签或样本编号"
          clearable
        />
      </div>
      <el-table :data="rows.slice((page - 1) * 20, page * 20)">
        <el-table-column
          v-for="k in ['code', 'question', 'answer', 'reference', 'tags'] as const"
          :key="k"
          :prop="k"
          :label="labels[k]"
          :min-width="['tags', 'code'].includes(k) ? 116 : 200"
          show-overflow-tooltip
        />
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="show(row)">编辑</el-button>
            <el-popconfirm title="确定删除这条样本？历史报告会保留。" @confirm="remove(row.id)">
              <template #reference><el-button link type="danger">删除</el-button></template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-model:current-page="page"
        :total="rows.length"
        :page-size="20"
        layout="total,prev,pager,next"
      />
    </div>
  </template>
  <el-drawer :model-value="!!current" title="编辑样本" size="540px" @close="current = 0">
    <el-form v-if="edit" label-position="top">
      <el-form-item v-for="(label, key) in labels" :key="key" :label="label">
        <el-input
          v-model="edit[key]"
          type="textarea"
          :autosize="{ minRows: 1, maxRows: 6 }"
          maxlength="32767"
        />
      </el-form-item>
      <el-form-item v-for="(_, key) in edit.extra" :key="key" :label="String(key)">
        <el-input v-model="edit.extra[key]" />
      </el-form-item>
      <el-checkbox v-model="confirmed">已确认修改内容脱敏且允许用于评测</el-checkbox>
    </el-form>
    <template #footer>
      <el-button
        type="primary"
        :disabled="!confirmed || !edit?.question.trim() || !edit?.answer.trim()"
        @click="save"
      >
        保存修改
      </el-button>
    </template>
  </el-drawer>
  <ImportDialog ref="importer" :dataset-id="id" @saved="load" />
  <LaunchDialog ref="launch" />
</template>
