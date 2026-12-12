import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import AppShell from '@/layouts/AppShell.vue'

export const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/login/LoginView.vue'),
    meta: { public: true, title: '管理员登录' },
  },
  {
    path: '/',
    component: AppShell,
    redirect: '/datasets',
    children: [
      {
        path: 'datasets',
        name: 'datasets',
        component: () => import('@/views/datasets/DatasetsView.vue'),
      },
      { path: 'datasets/:id', component: () => import('@/views/datasets/SamplesView.vue') },
      {
        path: 'evaluations',
        alias: '/runs',
        component: () => import('@/views/evaluations/EvaluationsView.vue'),
      },
      { path: 'reports/:id', component: () => import('@/views/reports/ReportsView.vue') },
      {
        path: 'metrics',
        alias: '/dimensions',
        component: () => import('@/views/metrics/MetricsView.vue'),
      },
      {
        path: 'settings',
        alias: '/providers',
        component: () => import('@/views/settings/SettingsView.vue'),
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/datasets',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const authStore = useAuthStore()
  if (to.meta.public) {
    if (authStore.isAuthenticated) {
      return { path: '/datasets' }
    }
    return true
  }

  if (!authStore.isAuthenticated) {
    return {
      path: '/login',
      query: to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : undefined,
    }
  }

  if (!authStore.hydrated) {
    const ok = await authStore.hydrateSession()
    if (!ok) {
      return {
        path: '/login',
        query: to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : undefined,
      }
    }
  }

  return true
})

export default router
