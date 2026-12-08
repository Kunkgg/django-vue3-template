<template>
  <el-card shadow="never">
    <div class="toolbar">
      <div class="filters">
        <el-input
          v-model="query.search"
          placeholder="搜索组件名 / 工程名 / 分支名..."
          clearable
          style="width: 240px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-select
          v-model="query.group"
          placeholder="按组件分组筛选"
          clearable
          filterable
          style="width: 230px"
          @change="handleSearch"
        >
          <el-option
            v-for="g in allGroups"
            :key="g.id"
            :label="`${g.group_name} (${g.search_version} / ${g.c_version})`"
            :value="g.id"
          />
        </el-select>
        <el-select
          v-model="query.search_version"
          placeholder="大版本号"
          clearable
          style="width: 120px"
          @change="handleSearch"
        >
          <el-option v-for="ver in searchVersionOptions" :key="ver" :label="ver" :value="ver" />
        </el-select>
        <el-select
          v-model="query.c_version"
          placeholder="C版本"
          clearable
          style="width: 110px"
          @change="handleSearch"
        >
          <el-option v-for="cv in cVersionOptions" :key="cv" :label="cv" :value="cv" />
        </el-select>
        <el-checkbox v-model="query.only_with_alerts" @change="handleSearch">
          仅看有告警
        </el-checkbox>
        <el-button @click="handleSearch">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>
    </div>

    <el-table v-loading="loading" :data="rows" stripe border style="width: 100%">
      <el-table-column label="组件名" min-width="210">
        <template #default="{ row }">
          <div class="group-cell">
            <span class="group-name">{{ row.group_detail?.group_name || '-' }}</span>
            <el-tag size="small" effect="plain">
              {{ row.group_detail?.search_version || '-' }}
            </el-tag>
            <el-tag size="small" type="info" effect="plain">
              {{ row.group_detail?.c_version || '-' }}
            </el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="project_name" label="工程名" min-width="200" show-overflow-tooltip />
      <el-table-column prop="branch_name" label="分支名" width="140">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.branch_name }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="最新扫描时间" width="180">
        <template #default="{ row }">
          <span v-if="row.latest_summary">{{ formatTime(row.latest_summary.start_time) }}</span>
          <span v-else class="muted-text">-</span>
        </template>
      </el-table-column>
      <el-table-column label="最新工程告警数" min-width="200">
        <template #default="{ row }">
          <template v-if="row.latest_summary">
            <div class="alert-count-cell">
              <el-button
                link
                :type="row.active_issue_count > 0 ? 'danger' : 'success'"
                @click="openIssueDrillDown(row.latest_summary.id)"
              >
                <strong>{{ row.active_issue_count }}</strong> 条
              </el-button>
              <span v-if="row.filtered_issue_count > 0" class="filtered-hint">
                （已过滤 {{ row.filtered_issue_count }} 条）
              </span>
            </div>
          </template>
          <el-tag v-else size="small" type="info" effect="plain">未扫描</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="110" fixed="right" align="center">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openHistory(row)">
            历史
          </el-button>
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
        @current-change="fetchAlerts"
        @size-change="handleSizeChange"
      />
    </div>
  </el-card>

  <ProjectHistoryDrawer
    v-model="historyDrawerVisible"
    :project="activeProject"
    @drill-down="openIssueDrillDown"
  />

  <SummaryIssuesDrawer v-model="issuesDrawerVisible" :summary-id="activeSummaryId" />
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { buildCheckApi } from '@/api/buildCheck'
import ProjectHistoryDrawer from '@/components/buildCheck/ProjectHistoryDrawer.vue'
import SummaryIssuesDrawer from '@/components/buildCheck/SummaryIssuesDrawer.vue'

const loading = ref(false)
const rows = ref([])
const allGroups = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

const query = reactive({
  search: '',
  group: '',
  search_version: '',
  c_version: '',
  only_with_alerts: false,
})

const searchVersionOptions = computed(() =>
  Array.from(new Set(allGroups.value.map((g) => g.search_version).filter(Boolean))),
)
const cVersionOptions = computed(() =>
  Array.from(new Set(allGroups.value.map((g) => g.c_version).filter(Boolean))),
)

const historyDrawerVisible = ref(false)
const activeProject = ref(null)

const issuesDrawerVisible = ref(false)
const activeSummaryId = ref(null)

function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString('zh-CN', { hour12: false })
}

async function fetchAllGroups() {
  allGroups.value = await buildCheckApi.groups.listAll()
}

async function fetchAlerts() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (query.search.trim()) params.search = query.search.trim()
    if (query.group) params.group = query.group
    if (query.search_version) params.search_version = query.search_version
    if (query.c_version) params.c_version = query.c_version
    if (query.only_with_alerts) params.only_with_alerts = 'true'
    const res = await buildCheckApi.alerts.overview(params)
    rows.value = res.results || []
    total.value = res.count || 0
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchAlerts()
}

function resetFilters() {
  query.search = ''
  query.group = ''
  query.search_version = ''
  query.c_version = ''
  query.only_with_alerts = false
  page.value = 1
  fetchAlerts()
}

function handleSizeChange() {
  page.value = 1
  fetchAlerts()
}

function openHistory(projectRow) {
  activeProject.value = projectRow
  historyDrawerVisible.value = true
}

function openIssueDrillDown(summaryId) {
  activeSummaryId.value = summaryId
  issuesDrawerVisible.value = true
}

onMounted(async () => {
  await fetchAllGroups()
  await fetchAlerts()
})
</script>

<style scoped>
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  gap: 12px;
  flex-wrap: wrap;
}

.filters {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.group-cell {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.group-name {
  font-weight: 500;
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

.muted-text {
  color: #9ca3af;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
