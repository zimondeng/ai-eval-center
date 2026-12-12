<script setup lang="ts">
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { Files, List, SetUp, Setting, Fold, Expand, SwitchButton } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/authStore'
const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const narrow = ref(false)
const links = [
  { name: '数据集', path: '/datasets', icon: Files },
  { name: '评测任务', path: '/evaluations', icon: List },
  { name: '评测指标', path: '/metrics', icon: SetUp },
  { name: '系统设置', path: '/settings', icon: Setting },
]
function logout() {
  auth.clearSession()
  router.replace('/login')
}
</script>
<template>
  <div class="shell" :class="{ narrow }">
    <aside>
      <div class="brand">
        <b class="brand-icon">
          <i />
          <i />
          <i />
        </b>
        <strong>AI 评测中心</strong>
      </div>
      <nav aria-label="主导航">
        <router-link
          v-for="l in links"
          :key="l.path"
          :to="l.path"
          :aria-label="l.name"
          :title="l.name"
          :class="{
            current:
              route.path.startsWith(l.path) ||
              (l.path === '/evaluations' && route.path.startsWith('/reports')),
          }"
        >
          <el-icon><component :is="l.icon" /></el-icon>
          <span>{{ l.name }}</span>
        </router-link>
      </nav>
      <div class="account">
        <el-avatar :size="30">{{ auth.user?.display_name.slice(0, 1) }}</el-avatar>
        <span>{{ auth.user?.display_name }}</span>
        <el-button
          text
          circle
          :icon="SwitchButton"
          aria-label="退出登录"
          title="退出登录"
          @click="logout"
        />
      </div>
    </aside>
    <main>
      <header class="crumbs">
        <el-button text :icon="narrow ? Expand : Fold" aria-label="切换侧栏" @click="narrow = !narrow" />
        <span>工作空间</span>
        /
        {{
          route.path.startsWith('/reports')
            ? '评测报告'
            : links.find((l) => route.path.startsWith(l.path))?.name || '评测中心'
        }}
      </header>
      <section class="page"><router-view :key="route.path" /></section>
    </main>
  </div>
</template>
