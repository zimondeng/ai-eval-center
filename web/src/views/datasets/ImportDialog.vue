<script setup lang="ts">
import { ref } from 'vue'
import { UploadFilled } from '@element-plus/icons-vue'
import { ElMessage, type UploadFile } from 'element-plus'
import { apiRequest } from '@/api/http'
import { labels, download, type Field } from '@/api/evaluation'
const props = defineProps<{ datasetId?: number }>()
const emit = defineEmits<{ saved: [id: number] }>()
type Preview = {
  columns: string[]
  mapping: Record<Field, string>
  rows: Record<string, string>[]
  valid: number
  invalid: number
  errors: string[]
}
const visible = ref(false),
  confirmed = ref(false),
  skip = ref(false),
  busy = ref(false)
const file = ref<File>(),
  name = ref(''),
  preview = ref<Preview>(),
  error = ref('')
function open() {
  file.value = undefined
  preview.value = undefined
  confirmed.value = false
  skip.value = false
  error.value = ''
  visible.value = true
}
defineExpose({ open })
async function choose(f: File) {
  file.value = f
  name.value = f.name.replace(/\.[^.]+$/, '').slice(0, 128)
  preview.value = undefined
  confirmed.value = false
  await submit(false)
}
async function submit(save: boolean) {
  if (!file.value || busy.value) return
  busy.value = true
  error.value = ''
  const data = new FormData()
  data.append('file', file.value)
  if (preview.value) data.append('mapping', JSON.stringify(preview.value.mapping))
  if (save) {
    data.append('save', 'true')
    data.append('name', name.value)
    data.append('confirmed', String(confirmed.value))
    data.append('skip_invalid', String(skip.value))
    if (props.datasetId) data.append('dataset_id', String(props.datasetId))
  }
  try {
    if (save) {
      const result = await apiRequest<{ id: number; count: number }>('/imports', {
        method: 'POST',
        body: data,
      })
      visible.value = false
      ElMessage.success(`已导入 ${result.count} 条样本`)
      emit('saved', result.id)
    } else {
      skip.value = false
      preview.value = await apiRequest<Preview>('/imports', { method: 'POST', body: data })
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <el-dialog
    v-model="visible"
    :title="datasetId ? '追加样本' : '导入数据集'"
    width="760px"
    class="import-dialog"
    destroy-on-close
    :close-on-click-modal="false"
    :show-close="!busy"
    :close-on-press-escape="!busy"
  >
    <div class="stack import-preview" v-loading="busy">
      <el-upload
        v-if="!preview"
        drag
        accept=".xlsx,.csv,.jsonl"
        :auto-upload="false"
        :show-file-list="false"
        :on-change="(f: UploadFile) => f.raw && choose(f.raw)"
      >
        <el-icon size="38" color="var(--el-color-primary)"><UploadFilled /></el-icon>
        <h3>拖入文件或点击选择</h3>
        <small>Excel 首个工作表、CSV 或 JSONL · 最多 20 MB / 10,000 条</small>
      </el-upload>
      <div class="bar">
        <span>{{ file?.name }}</span>
        <el-button v-if="preview" link @click="open">重新选择</el-button>
        <el-button link type="primary" @click="download('/imports/template', '问答样本模板')">
          下载 Excel 模板
        </el-button>
      </div>
      <el-alert v-if="error" type="error" :title="error" :closable="false" />
      <template v-if="preview">
        <el-form label-position="top" :disabled="busy">
          <el-form-item v-if="!datasetId" label="数据集名称" required>
            <el-input v-model="name" maxlength="128" />
          </el-form-item>
          <div class="grid">
            <el-form-item
              v-for="(label, key) in labels"
              :key="key"
              :label="label"
              :required="key === 'question' || key === 'answer'"
            >
              <el-select
                v-model="preview.mapping[key]"
                clearable
                :value-on-clear="''"
                placeholder="选择文件列"
                @change="submit(false)"
              >
                <el-option v-for="c in preview.columns" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
          </div>
        </el-form>
        <div>
          <h3>数据预览 · 前 {{ preview.rows.length }} 行</h3>
          <el-table :data="preview.rows" size="small" max-height="210">
            <el-table-column
              v-for="c in preview.columns"
              :key="c"
              :label="c"
              min-width="136"
              show-overflow-tooltip
            >
              <template #default="{ row }">{{ row[c] }}</template>
            </el-table-column>
          </el-table>
        </div>
        <div>
          <strong>可导入 {{ preview.valid }} 条</strong>
          · 错误 {{ preview.invalid }} 条
          <template v-if="preview.invalid">
            <div class="bad" style="max-height: 100px; overflow: auto">
              <p v-for="e in preview.errors" :key="e">{{ e }}</p>
            </div>
            <el-checkbox v-model="skip">跳过 {{ preview.invalid }} 条错误数据</el-checkbox>
          </template>
          <div><el-checkbox v-model="confirmed">我已确认数据已脱敏且允许用于评测</el-checkbox></div>
        </div>
      </template>
    </div>
    <template #footer>
      <el-button :disabled="busy" @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        :loading="busy"
        :disabled="
          !confirmed ||
          !preview?.valid ||
          (!!preview.invalid && !skip) ||
          !!error ||
          (!datasetId && !name.trim())
        "
        @click="submit(true)"
      >
        确认导入
      </el-button>
    </template>
  </el-dialog>
</template>
