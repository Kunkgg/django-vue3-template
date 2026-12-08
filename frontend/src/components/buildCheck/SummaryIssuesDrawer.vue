<template>
  <el-drawer
    :model-value="modelValue"
    :title="drawerTitle"
    size="82%"
    destroy-on-close
    append-to-body
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="summaryInfo" class="summary-meta">
      <div class="meta-items">
        <span><strong>组件：</strong>{{ summaryInfo.group_name }}</span>
        <el-tag size="small" effect="plain">{{ summaryInfo.search_version }}</el-tag>
        <el-tag size="small" type="info" effect="plain">{{ summaryInfo.c_version }}</el-tag>
        <span><strong>工程：</strong>{{ summaryInfo.project_name }}</span>
        <span><strong>分支：</strong>{{ summaryInfo.branch_name }}</span>
        <span><strong>扫描时间：</strong>{{ formatTime(summaryInfo.start_time) }}</span>
      </div>
      <el-link
        v-if="summaryInfo.url"
        :href="summaryInfo.url"
        target="_blank"
        type="primary"
        :underline="false"
      >
        查看原始报告 ↗
      </el-link>
    </div>

    <div class="drawer-toolbar">
      <el-radio-group v-model="statusFilter" size="default" @change="handleStatusChange">
        <el-radio-button value="active">
          有效告警（{{ counts.active }}）
        </el-radio-button>
        <el-radio-button value="filtered">
          白名单已过滤（{{ counts.filtered }}）
        </el-radio-button>
        <el-radio-button value="all">
          全部（{{ counts.total }}）
        </el-radio-button>
      </el-radio-group>

      <div class="filters">
        <el-input
          v-model="search"
          placeholder="搜索文件路径 / 规则名 / 源码片段..."
          clearable
          style="width: 280px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-button @click="handleSearch">查询</el-button>
      </div>
    </div>

    <el-table v-loading="loading" :data="issues" stripe border style="width: 100%">
      <el-table-column prop="rule_name" label="规则名称" width="220" show-overflow-tooltip>
        <template #default="{ row }">
          <div class="rule-cell">
            <span>{{ row.rule_name }}</span>
            <el-tag v-if="row.is_whitelisted" size="small" type="info" effect="plain">
              已白名单过滤
            </el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="file_path" label="文件路径" min-width="240" show-overflow-tooltip />
      <el-table-column prop="src" label="源码片段" min-width="300">
        <template #default="{ row }">
          <code class="src-snippet">{{ row.src || '-' }}</code>
        </template>
      </el-table-column>
    </el-table>

    <div class="pagination-wrap">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @current-change="fetchIssues"
        @size-change="handleSizeChange"
      />
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { buildCheckApi } from '@/api/buildCheck'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  summaryId: { type: Number, default: null },
})

const emit = defineEmits(['update:modelValue'])

const loading = ref(false)
const issues = ref([])
const summaryInfo = ref(null)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const statusFilter = ref('active')
const search = ref('')
const counts = reactive({
  active: 0,
  filtered: 0,
  total: 0,
})

const drawerTitle = computed(() =>
  summaryInfo.value
    ? `告警详情 - ${summaryInfo.value.project_name}@${summaryInfo.value.branch_name}`
    : '告警详情',
)

function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString('zh-CN', { hour12: false })
}

async function fetchIssues() {
  if (!props.summaryId) return
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
      status: statusFilter.value,
    }
    if (search.value.trim()) params.search = search.value.trim()
    const res = await buildCheckApi.alerts.summaryIssues(props.summaryId, params)
    issues.value = res.results || []
    total.value = res.count || 0
    summaryInfo.value = res.summary || null
    if (res.counts) {
      counts.active = res.counts.active || 0
      counts.filtered = res.counts.filtered || 0
      counts.total = res.counts.total || 0
    }
  } finally {
    loading.value = false
  }
}

function handleStatusChange() {
  page.value = 1
  fetchIssues()
}

function handleSearch() {
  page.value = 1
  fetchIssues()
}

function handleSizeChange() {
  page.value = 1
  fetchIssues()
}

watch(
  () => [props.modelValue, props.summaryId],
  ([visible, sid]) => {
    if (visible && sid) {
      statusFilter.value = 'active'
      search.value = ''
      page.value = 1
      fetchIssues()
    }
  },
)
</script>

<style scoped>
.summary-meta {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 12px 14px;
  margin-bottom: 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 13px;
  color: #374151;
}

.meta-items {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.drawer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  gap: 12px;
  flex-wrap: wrap;
}

.filters {
  display: flex;
  align-items: center;
  gap: 8px;
}

.rule-cell {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.src-snippet {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  color: #1f2937;
  background: #f3f4f6;
  padding: 2px 6px;
  border-radius: 4px;
  display: inline-block;
  word-break: break-all;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
