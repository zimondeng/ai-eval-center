import { mount, flushPromises } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import LaunchDialog from '@/views/evaluations/LaunchDialog.vue'
import ImportDialog from '@/views/datasets/ImportDialog.vue'
import ReportsView from '@/views/reports/ReportsView.vue'
import { apiRequest } from '@/api/http'

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
  useRoute: () => ({ params: { id: 1 } }),
}))
vi.mock('@/api/http', () => ({ apiRequest: vi.fn(), formatReadableError: String }))
const request = vi.mocked(apiRequest)
afterEach(() => {
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

it('preselects available built-ins and explains why others are unavailable', async () => {
  request
    .mockResolvedValueOnce([{ id: 1, name: '售后', count: 12, reference: 0, context: 4 }])
    .mockResolvedValueOnce([
      { code: 'a', name: '相关性', kind: 'model', builtin: true, needs: [] },
      { code: 'b', name: '正确性', kind: 'model', builtin: true, needs: ['reference'] },
      { code: 'c', name: '忠实度', kind: 'model', builtin: true, needs: ['context'] },
    ])
    .mockResolvedValueOnce([{ is_default: true, provider_code: 'demo', provider_name: '评分模型' }])
  const wrapper = mount(LaunchDialog, {
    attachTo: document.body,
    global: { stubs: { RouterLink: true } },
  })
  await wrapper.vm.open(1)
  await flushPromises()
  const choices = Array.from(document.querySelectorAll<HTMLInputElement>('input[type=checkbox]'))
  expect(choices.map((c) => c.checked)).toEqual([true, false, true])
  expect(choices[1].disabled).toBe(true)
  expect(document.body.textContent).toContain('缺少参考答案')
  wrapper.unmount()
})

it('requires both permission and explicit skip before importing a partially invalid file', async () => {
  request.mockResolvedValueOnce({
    columns: ['问题', '回答'],
    mapping: { question: '问题', answer: '回答' },
    rows: [],
    valid: 1,
    invalid: 1,
    errors: ['第 3 行缺少实际回答'],
  })
  const wrapper = mount(ImportDialog, { attachTo: document.body })
  wrapper.vm.open()
  await flushPromises()
  const input = document.querySelector<HTMLInputElement>('input[type=file]')!
  Object.defineProperty(input, 'files', { value: [new File(['Q,A'], '问答.csv')] })
  input.dispatchEvent(new Event('change'))
  await flushPromises()
  const save = document.querySelector<HTMLButtonElement>('.el-dialog__footer .el-button--primary')!
  const checks = document.querySelectorAll<HTMLElement>('label.el-checkbox')
  expect(save.disabled).toBe(true)
  checks[1].click()
  await flushPromises()
  expect(save.disabled).toBe(true)
  checks[0].click()
  await flushPromises()
  expect(save.disabled).toBe(false)
  wrapper.unmount()
})

it('does not show a zero score for a task with no valid results', async () => {
  request.mockResolvedValueOnce({
    status: 'completed',
    counts: { failed: 1 },
    total: 1,
    rate: null,
    rows: [],
    metrics: [],
    stats: { overall: { value: null, count: 0 } },
  })
  const wrapper = mount(ReportsView, { global: { stubs: { RouterLink: true } } })
  await flushPromises()
  expect(wrapper.findAll('.totals b').map((e) => e.text())).toEqual(['—', '—', '0 / 1', '1'])
  expect(wrapper.text()).toContain('重试失败样本')
  wrapper.unmount()
})
