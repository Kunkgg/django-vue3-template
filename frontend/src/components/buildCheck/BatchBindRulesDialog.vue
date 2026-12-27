<template>
  <el-dialog
    :model-value="modelValue"
    :title="dialogTitle"
    width="880px"
    top="6vh"
    destroy-on-close
    append-to-body
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="target-summary">
      <div class="summary-line">
        <span class="label">目标工程（{{ projects.length }} 个）：</span>
        <el-tag
          v-for="proj in previewProjects"
          :key="proj.id"
          size="small"
          effect="plain"
          style="margin-right: 6px"
        >
          {{ proj.project_name }}@{{ proj.branch_name }}
        </el-tag>
        <span v-if="projects.length > 5" class="more-hint">
          等共 {{ projects.length }} 个工程
        </span>
      </div>

      <div class="mode-row">
        <span class="label">操作模式：</span>
        <el-radio-group v-model="mode" size="small">
          <el-radio-button value="add">追加绑定</el-radio-button>
          <el-radio-button value="remove">批量解绑</el-radio-button>
          <el-radio-button value="replace">全量覆盖</el-radio-button>
        </el-radio-group>
        <span class="mode-tip">
          <template v-if="mode === 'add'">保留工程原有白名单，新增勾选的规则</template>
          <template v-else-if="mode === 'remove'">仅从目标工程移除勾选的规则</template>
          <template v-else>将目标工程的白名单完全替换为当前勾选集合（可清空）</template>
        </span>
      </div>
    </div>

    <div class="picker-toolbar">
      <div class="filters">
        <el-input
          v-model="search"
          placeholder="搜索规则ID / 规则名称 / 描述 / 备注..."
          clearable
          style="width: 300px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-button @click="handleSearch">查询</el-button>
      </div>
      <div class="selection-info">
        <span
          >已选规则：<strong>{{ selectedIds.size }}</strong> 条</span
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
      :data="rulesList"
      stripe
      border
      max-height="380"
      style="width: 100%"
      @select="handleSelectRow"
      @select-all="handleSelectAll"
    >
      <el-table-column type="selection" width="48" />
      <el-table-column prop="rule_id" label="规则ID" width="120" />
      <el-table-column prop="rule_name" label="规则名称" min-width="190" show-overflow-tooltip />
      <el-table-column prop="description" label="描述" min-width="220" show-overflow-tooltip />
      <el-table-column prop="remark" label="备注" width="140" show-overflow-tooltip />
    </el-table>

    <div class="pagination-wrap">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @current-change="fetchRules"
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
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { buildCheckApi } from '@/api/buildCheck'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  projects: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const loading = ref(false)
const submitting = ref(false)
const tableRef = ref()
const rulesList = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const search = ref('')
const mode = ref('add')
const selectedIds = ref(new Set())

const isSingle = computed(() => props.projects.length === 1)
const dialogTitle = computed(() =>
  isSingle.value
    ? `配置白名单规则 - ${props.projects[0]?.project_name}@${props.projects[0]?.branch_name}`
    : `批量配置白名单规则（已选 ${props.projects.length} 个工程）`,
)
const previewProjects = computed(() => props.projects.slice(0, 5))

async function syncTableSelection() {
  await nextTick()
  if (!tableRef.value) return
  rulesList.value.forEach((row) => {
    tableRef.value.toggleRowSelection(row, selectedIds.value.has(row.id))
  })
}

async function fetchRules() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (search.value.trim()) params.search = search.value.trim()
    const res = await buildCheckApi.whitelistRules.list(params)
    rulesList.value = res.results || []
    total.value = res.count || 0
    await syncTableSelection()
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchRules()
}

function handleSizeChange() {
  page.value = 1
  fetchRules()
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
    rulesList.value.forEach((row) => next.add(row.id))
  } else {
    rulesList.value.forEach((row) => next.delete(row.id))
  }
  selectedIds.value = next
}

function clearSelection() {
  selectedIds.value = new Set()
  tableRef.value?.clearSelection()
}

async function handleSubmit() {
  const ruleIds = Array.from(selectedIds.value)
  if (mode.value !== 'replace' && ruleIds.length === 0) {
    ElMessage.warning('请至少选择一条白名单规则')
    return
  }
  submitting.value = true
  try {
    await buildCheckApi.projects.batchBindRules({
      project_ids: props.projects.map((p) => p.id),
      rule_ids: ruleIds,
      mode: mode.value,
    })
    ElMessage.success('白名单绑定配置已更新')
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
      search.value = ''
      page.value = 1
      if (props.projects.length === 1) {
        mode.value = 'replace'
        selectedIds.value = new Set(props.projects[0].white_list_rule_ids || [])
      } else {
        mode.value = 'add'
        selectedIds.value = new Set()
      }
      fetchRules()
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

.more-hint,
.mode-tip {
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
