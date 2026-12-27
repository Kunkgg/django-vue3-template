<template>
  <el-dialog
    :model-value="modelValue"
    :title="`批量绑定/解绑工程（已选 ${rules.length} 条规则）`"
    width="920px"
    top="6vh"
    destroy-on-close
    append-to-body
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="target-summary">
      <div class="summary-line">
        <span class="label">目标规则（{{ rules.length }} 条）：</span>
        <el-tag
          v-for="rule in previewRules"
          :key="rule.id"
          size="small"
          effect="plain"
          style="margin-right: 6px"
        >
          {{ rule.rule_id }} · {{ rule.rule_name }}
        </el-tag>
        <span v-if="rules.length > 4" class="more-hint"> 等共 {{ rules.length }} 条规则 </span>
      </div>

      <div class="mode-row">
        <span class="label">操作模式：</span>
        <el-radio-group v-model="mode" size="small">
          <el-radio-button value="add">追加绑定到工程</el-radio-button>
          <el-radio-button value="remove">从工程批量解绑</el-radio-button>
        </el-radio-group>
      </div>
    </div>

    <div class="picker-toolbar">
      <div class="filters">
        <el-input
          v-model="filters.search"
          placeholder="搜索工程名 / 分支名 / 组件名..."
          clearable
          style="width: 230px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-select
          v-model="filters.group"
          placeholder="按组件分组筛选"
          clearable
          filterable
          style="width: 220px"
          @change="handleSearch"
        >
          <el-option
            v-for="g in groups"
            :key="g.id"
            :label="`${g.group_name} (${g.search_version} / ${g.c_version})`"
            :value="g.id"
          />
        </el-select>
        <el-select
          v-model="filters.search_version"
          placeholder="大版本号"
          clearable
          style="width: 120px"
          @change="handleSearch"
        >
          <el-option v-for="ver in versionOptions" :key="ver" :label="ver" :value="ver" />
        </el-select>
        <el-button @click="handleSearch">查询</el-button>
      </div>
      <div class="selection-info">
        <span
          >已选工程：<strong>{{ selectedIds.size }}</strong> 个</span
        >
        <el-button
          v-if="selectedIds.size > 0"
          link
          type="danger"
          size="small"
          @click="clearSelection"
        >
          清空已选
        </el-button>
      </div>
    </div>

    <el-table
      ref="tableRef"
      v-loading="loading"
      :data="projectList"
      stripe
      border
      max-height="380"
      style="width: 100%"
      @select="handleSelectRow"
      @select-all="handleSelectAll"
    >
      <el-table-column type="selection" width="48" />
      <el-table-column prop="project_name" label="工程名" min-width="180" show-overflow-tooltip />
      <el-table-column prop="branch_name" label="分支名" width="130" />
      <el-table-column label="所属组件" min-width="140">
        <template #default="{ row }">
          {{ row.group_detail?.group_name || '-' }}
        </template>
      </el-table-column>
      <el-table-column label="版本信息" width="150">
        <template #default="{ row }">
          <el-tag size="small" effect="plain" style="margin-right: 4px">
            {{ row.group_detail?.search_version || '-' }}
          </el-tag>
          <el-tag size="small" type="info" effect="plain">
            {{ row.group_detail?.c_version || '-' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="white_list_rule_count" label="已绑规则" width="90" align="center" />
    </el-table>

    <div class="pagination-wrap">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @current-change="fetchProjects"
        @size-change="handleSizeChange"
      />
    </div>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleSubmit"> 确认执行 </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { buildCheckApi } from '@/api/buildCheck'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  rules: { type: Array, default: () => [] },
  groups: { type: Array, default: () => [] },
  defaultMode: { type: String, default: 'add' },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const loading = ref(false)
const submitting = ref(false)
const tableRef = ref()
const projectList = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const mode = ref('add')
const selectedIds = ref(new Set())

const filters = reactive({
  search: '',
  group: '',
  search_version: '',
})

const previewRules = computed(() => props.rules.slice(0, 4))
const versionOptions = computed(() =>
  Array.from(new Set(props.groups.map((g) => g.search_version).filter(Boolean))),
)

async function syncTableSelection() {
  await nextTick()
  if (!tableRef.value) return
  projectList.value.forEach((row) => {
    tableRef.value.toggleRowSelection(row, selectedIds.value.has(row.id))
  })
}

async function fetchProjects() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (filters.search.trim()) params.search = filters.search.trim()
    if (filters.group) params.group = filters.group
    if (filters.search_version) params.search_version = filters.search_version
    const res = await buildCheckApi.projects.list(params)
    projectList.value = res.results || []
    total.value = res.count || 0
    await syncTableSelection()
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchProjects()
}

function handleSizeChange() {
  page.value = 1
  fetchProjects()
}

function handleSelectRow(selection, row) {
  const next = new Set(selectedIds.value)
  if (selection.some((item) => item.id === row.id)) {
    next.add(row.id)
  } else {
    next.delete(row.id)
  }
  selectedIds.value = next
}

function handleSelectAll(selection) {
  const next = new Set(selectedIds.value)
  if (selection.length > 0) {
    projectList.value.forEach((row) => next.add(row.id))
  } else {
    projectList.value.forEach((row) => next.delete(row.id))
  }
  selectedIds.value = next
}

function clearSelection() {
  selectedIds.value = new Set()
  tableRef.value?.clearSelection()
}

async function handleSubmit() {
  const projectIds = Array.from(selectedIds.value)
  if (projectIds.length === 0) {
    ElMessage.warning('请至少选择一个目标工程')
    return
  }
  submitting.value = true
  try {
    await buildCheckApi.whitelistRules.batchBindProjects({
      rule_ids: props.rules.map((r) => r.id),
      project_ids: projectIds,
      mode: mode.value,
    })
    ElMessage.success(mode.value === 'add' ? '批量绑定工程成功' : '批量解绑工程成功')
    emit('saved')
    emit('update:modelValue', false)
  } finally {
    submitting.value = false
  }
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      filters.search = ''
      filters.group = ''
      filters.search_version = ''
      page.value = 1
      mode.value = props.defaultMode || 'add'
      selectedIds.value = new Set()
      fetchProjects()
    }
  },
)
</script>

<style scoped>
.target-summary {
  background: #f8fafc;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 12px 14px;
  margin-bottom: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.summary-line,
.mode-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 13px;
}

.label {
  color: #374151;
  font-weight: 500;
}

.more-hint {
  color: #6b7280;
  font-size: 12px;
}

.picker-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  gap: 10px;
  flex-wrap: wrap;
}

.filters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.selection-info {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #4b5563;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
</style>
