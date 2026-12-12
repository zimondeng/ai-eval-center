import { apiRequest } from './http'

export const labels = {
  question: '问题',
  answer: '实际回答',
  reference: '参考答案',
  context: '参考上下文',
  tags: '标签',
  code: '样本编号',
}
export type Field = keyof typeof labels
export type Sample = Record<Field, string> & { extra: Record<string, string> }
export type Dataset = {
  id: number
  name: string
  count: number
  reference: number
  context: number
  tags: string[]
  updated: string
}
export const kinds = {
  model: '模型评测',
  contains: '包含关键词',
  exact: '与参考答案完全匹配',
  regex: '正则匹配',
  length: '最大字数',
}
export type Definition = {
  name: string
  kind: keyof typeof kinds
  instructions: string
  needs: ('reference' | 'context')[]
  criteria: string[]
}
export type Metric = Definition & { code: string; version: number; builtin: boolean; weight?: number }
export type Task = {
  id: number
  name: string
  dataset_name: string
  model: string
  status: string
  total: number
  done: number
  created: string
  threshold: number
}
export const states: Record<string, string> = {
  running: '评测中',
  completed: '已完成',
  stopped: '已停止',
  interrupted: '已中断',
  rejected: '未通过',
  passed: '通过',
  failed: '评测失败',
  na: '不适用',
  pending: '未评测',
}
export type Result = {
  sample: Sample
  sample_id: number
  status: string
  score?: number
  error?: string
  scores: Record<string, { score: number; reason?: string }>
}
export type Stats = Record<string, { value: number | null; count: number }>
export type Report = Task & {
  rows: Result[]
  metrics: Metric[]
  rate: number | null
  counts: Record<string, number>
  stats: Stats
}
export const date = (utc: string) =>
  new Date(utc + 'Z').toLocaleString('zh-CN', {
    hour12: false,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
export async function download(path: string, name: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(await apiRequest<Blob>(path, { download: true }))
  link.download = name + '.xlsx'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
