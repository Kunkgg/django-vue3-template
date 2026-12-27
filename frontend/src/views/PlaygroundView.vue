<template>
  <el-space direction="vertical" fill :size="16" style="width: 100%">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>后端连通性快速检测</span>
          <el-button type="primary" size="small" :loading="checking" @click="checkHealth">
            测试 /api/health/
          </el-button>
        </div>
      </template>

      <div v-if="healthResult">
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="状态">
            <el-tag type="success">{{ healthResult.status }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="服务名">{{ healthResult.service }}</el-descriptions-item>
          <el-descriptions-item label="服务器时间">{{
            healthResult.server_time
          }}</el-descriptions-item>
        </el-descriptions>
      </div>
      <el-empty v-else description="点击右上角按钮测试前后端代理连通性" :image-size="60" />
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span>空白实验画布（Playground）</span>
      </template>
      <!-- 在这里自由粘贴 Element Plus 组件、图表、富文本编辑器或第三方插件 Demo -->
      <el-alert
        title="直接编辑 frontend/src/views/PlaygroundView.vue 开始你的原型实验"
        type="info"
        :closable="false"
        show-icon
      />
    </el-card>
  </el-space>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { authApi } from '@/api/auth'

const checking = ref(false)
const healthResult = ref(null)

async function checkHealth() {
  checking.value = true
  try {
    healthResult.value = await authApi.healthCheck()
    ElMessage.success('后端连接正常')
  } finally {
    checking.value = false
  }
}
</script>

<style scoped>
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
</style>
