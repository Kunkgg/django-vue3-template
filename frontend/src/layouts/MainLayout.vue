<template>
  <el-container class="layout-root">
    <el-aside width="220px" class="layout-aside">
      <div class="brand">
        <el-icon :size="20" color="#409eff"><Cpu /></el-icon>
        <span>Prototype Lab</span>
      </div>
      <el-menu
        :default-active="route.path"
        router
        background-color="#1f2937"
        text-color="#d1d5db"
        active-text-color="#409eff"
        class="aside-menu"
      >
        <el-menu-item index="/notes">
          <el-icon><Document /></el-icon>
          <span>实验笔记</span>
        </el-menu-item>
        <el-menu-item index="/build-check">
          <el-icon><Setting /></el-icon>
          <span>工程配置管理</span>
        </el-menu-item>
        <el-menu-item index="/build-check/alerts">
          <el-icon><Warning /></el-icon>
          <span>告警查询</span>
        </el-menu-item>
        <el-menu-item index="/code-quality/projects">
          <el-icon><Collection /></el-icon>
          <span>CQ 工程配置</span>
        </el-menu-item>
        <el-menu-item index="/code-quality/rules">
          <el-icon><Finished /></el-icon>
          <span>基线规则管理</span>
        </el-menu-item>
        <el-menu-item index="/playground">
          <el-icon><MagicStick /></el-icon>
          <span>Playground</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="layout-header">
        <div class="header-left">
          <span class="page-title">{{ route.meta.title || '工作台' }}</span>
        </div>
        <div class="header-right">
          <el-button link type="primary" @click="openSwagger">
            <el-icon><Link /></el-icon>
            <span>API 文档</span>
          </el-button>
          <el-divider direction="vertical" />
          <span class="username">
            {{ authStore.user?.nickname || authStore.user?.username || '已登录' }}
          </span>
          <el-button size="small" @click="handleLogout">退出</el-button>
        </div>
      </el-header>

      <el-main class="layout-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

onMounted(() => {
  if (!authStore.user) {
    authStore.fetchMe().catch(() => {})
  }
})

function openSwagger() {
  window.open('http://127.0.0.1:8000/api/docs/', '_blank')
}

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout-root {
  height: 100vh;
}

.layout-aside {
  background-color: #1f2937;
  color: #f9fafb;
  display: flex;
  flex-direction: column;
}

.brand {
  height: 56px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 20px;
  font-size: 16px;
  font-weight: 600;
  border-bottom: 1px solid #374151;
}

.aside-menu {
  border-right: none;
  flex: 1;
}

.layout-header {
  height: 56px;
  background: #ffffff;
  border-bottom: 1px solid #e5e7eb;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}

.page-title {
  font-size: 16px;
  font-weight: 600;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.username {
  font-size: 14px;
  color: #4b5563;
}

.layout-main {
  background-color: #f5f7fa;
  padding: 20px 24px;
}
</style>
