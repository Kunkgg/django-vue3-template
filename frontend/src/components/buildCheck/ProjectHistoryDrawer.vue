<template>
  <el-drawer
    :model-value="modelValue"
    :title="drawerTitle"
    size="780px"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="project" class="project-meta">
      <span><strong>组件：</strong>{{ project.group_detail?.group_name || '-' }}</span>
      <el-tag size="small" effect="plain">{{ project.group_detail?.search_version || '-' }}</el-tag>
      <el-tag size="small" type="info" effect="plain">
        {{ project.group_detail?.c_version || '-' }}
      </el-tag>
      <span><strong>工程：</strong>{{ project.project_name }}</span>
      <span><strong>分支：</strong>{{ project.branch_name }}</span>
    </div>

    <el-table v-loading="loading" :data="summaries" stripe border style="width: 100%">
      <el-table-column prop="id" label="记录ID" width="85" align="center" />
      <el-table-column label="扫描时间" width="180">
        <template #default="{ row }">
          {{ formatTime(row.start_time) }}
        </template>
      </el-table-column>
      <el-table-column label="告警数（点击下钻）" min-width="190">
        <template #default="{ row }">
          <div class="alert-count-cell">
            <el-button
              link
              :type="row.active_issue_count > 0 ? 'danger' : 'success'"
              @click="emit('drill-down', row.id)"
            >
              <strong>{{ row.active_issue_count }}</strong> 条
            </el-button>
            <span v-if="row.filtered_issue_count > 0" class="filtered-hint">
              （已过滤 {{ row.filtered_issue_count }} 条）
            </span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="扫描报告" width="110" align="center">
        <template #default="{ row }">
          <el-link
            v-if="row.url"
            :href="row.url"
            target="_blank"
            type="primary"
            :underline="false"
          >
            报告 ↗
          </el-link>
          <span v-else>-</span>
        </template>
      </el-table-column>
    </el-table>

    <div class="pagination-wrap">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @current-change="fetchHistory"
        @size-change="handleSizeChange"
      />
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { buildCheckApi } from '@/api/buildCheck'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  project: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'drill-down'])

const loading = ref(false)
const summaries = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)

const drawerTitle = computed(() =>
  props.project
    ? `扫描历史 - ${props.project.project_name}@${props.project.branch_name}`
    : '扫描历史',
)

function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString('zh-CN', { hour12: false })
}

async function fetchHistory() {
  if (!props.project?.id) return
  loading.value = true
  try {
    const res = await buildCheckApi.projects.summaries(props.project.id, {
      page: page.value,
      page_size: pageSize.value,
    })
    summaries.value = res.results || []
    total.value = res.count || 0
  } finally {
    loading.value = false
  }
}

function handleSizeChange() {
  page.value = 1
  fetchHistory()
}

watch(
  () => [props.modelValue, props.project?.id],
  ([visible, pid]) => {
    if (visible && pid) {
      page.value = 1
      fetchHistory()
    }
  },
)
</script>

<style scoped>
.project-meta {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 10px 14px;
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 13px;
  color: #374151;
}

.alert-count-cell {
  display: flex;
  align-items: center;
  gap: 4px;
}

.filtered-hint {
  font-size: 12px;
  color: #6b7280;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
