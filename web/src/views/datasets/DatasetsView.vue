<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Search, FolderOpened, Document, Download } from '@element-plus/icons-vue'
import { apiRequest } from '@/api/http'
import { download, date, type Dataset } from '@/api/evaluation'
import ImportDialog from './ImportDialog.vue'
import LaunchDialog from '@/views/evaluations/LaunchDialog.vue'
const router = useRouter(),
  rows = ref<Dataset[]>([]),
  q = ref(''),
  tag = ref(''),
  page = ref(1),
  loading = ref(true)
const importer = ref<InstanceType<typeof ImportDialog>>(),
  launch = ref<InstanceType<typeof LaunchDialog>>()
const tags = computed(() => [...new Set(rows.value.flatMap((r) => r.tags))])
const filtered = computed(() =>
  rows.value.filter(
    (r) =>
      r.name.toLowerCase().includes(q.value.trim().toLowerCase()) &&
      (!tag.value || r.tags.includes(tag.value)),
  ),
)
watch([q, tag], () => (page.value = 1))
onMounted(async () => {
  try {
    rows.value = await apiRequest('/imports')
  } finally {
    loading.value = false
  }
})
</script>
<template>
  <div class="bar">
    <h1>数据集</h1>
    <el-button type="primary" :icon="Plus" @click="importer?.open()">导入数据集</el-button>
  </div>
  <div class="card" v-loading="loading">
    <div v-if="!rows.length && !loading" class="empty">
      <el-icon><FolderOpened /></el-icon>
      <h2>导入第一份问答数据</h2>
      <p class="muted">准备好问题和实际回答两列，就可以开始评测。</p>
      <div class="actions">
        <el-button :icon="Download" @click="download('/imports/template', '问答样本模板')">
          下载模板
        </el-button>
        <el-button type="primary" @click="importer?.open()">选择文件</el-button>
      </div>
    </div>
    <template v-else>
      <div class="toolbar">
        <el-input v-model="q" clearable :prefix-icon="Search" placeholder="搜索数据集" />
        <el-select v-model="tag" clearable placeholder="全部标签">
          <el-option v-for="t in tags" :key="t" :value="t" />
        </el-select>
      </div>
      <el-table :data="filtered.slice((page - 1) * 15, page * 15)" empty-text="未找到匹配的数据集">
        <el-table-column label="数据集名称" min-width="220">
          <template #default="{ row }">
            <router-link class="actions" :to="`/datasets/${row.id}`">
              <el-icon size="18"><Document /></el-icon>
              {{ row.name }}
            </router-link>
          </template>
        </el-table-column>
        <el-table-column prop="count" label="样本数" width="110" />
        <el-table-column label="标签" min-width="145" show-overflow-tooltip>
          <template #default="{ row }">{{ row.tags.join('、') || '—' }}</template>
        </el-table-column>
        <el-table-column label="更新时间" width="190">
          <template #default="{ row }">{{ date(row.updated) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" :disabled="!row.count" @click="launch?.open(row.id)">
              开始评测
            </el-button>
            <el-button link @click="download(`/imports/${row.id}/export`, row.name)">导出</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="filtered.length > 15"
        v-model:current-page="page"
        :total="filtered.length"
        :page-size="15"
        layout="total,prev,pager,next"
      />
    </template>
  </div>
  <ImportDialog ref="importer" @saved="(id) => router.push(`/datasets/${id}`)" />
  <LaunchDialog ref="launch" />
</template>
