<template>
  <el-drawer
    :model-value="modelValue"
    title="白名单规则管理（WhiteListRule）"
    size="84%"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="drawer-toolbar">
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
      <div class="actions">
        <el-button
          type="success"
          plain
          :disabled="selectedMap.size === 0"
          @click="openBatchBind('add')"
        >
          批量绑定工程（{{ selectedMap.size }}）
        </el-button>
        <el-button
          type="warning"
          plain
          :disabled="selectedMap.size === 0"
          @click="openBatchBind('remove')"
        >
          批量解绑工程
        </el-button>
        <el-button v-if="selectedMap.size > 0" link type="danger" @click="clearSelection">
          清空勾选
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          <span>新建规则</span>
        </el-button>
      </div>
    </div>

    <el-table
      ref="tableRef"
      v-loading="loading"
      :data="rulesList"
      stripe
      border
      style="width: 100%"
      @select="handleSelectRow"
      @select-all="handleSelectAll"
    >
      <el-table-column type="selection" width="48" />
      <el-table-column prop="rule_id" label="规则ID" width="120" />
      <el-table-column prop="rule_name" label="规则名称" min-width="180" show-overflow-tooltip />
      <el-table-column prop="description" label="规则描述" min-width="220" show-overflow-tooltip />
      <el-table-column prop="remark" label="备注" width="150" show-overflow-tooltip />
      <el-table-column prop="project_count" label="已绑工程" width="95" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.project_count > 0 ? 'primary' : 'info'" effect="plain">
            {{ row.project_count }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="更新时间" width="165">
        <template #default="{ row }">
          {{ formatTime(row.update_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="190" fixed="right">
        <template #default="{ row }">
          <el-button link type="success" size="small" @click="openSingleBind(row)">
            绑定工程
          </el-button>
          <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
          <el-popconfirm title="确认删除该白名单规则吗？" @confirm="handleDelete(row.id)">
            <template #reference>
              <el-button link type="danger" size="small">删除</el-button>
            </template>
          </el-popconfirm>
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
        @current-change="fetchRules"
        @size-change="handleSizeChange"
      />
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑白名单规则' : '新建白名单规则'"
      width="540px"
      append-to-body
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="88px">
        <el-form-item label="规则ID" prop="rule_id">
          <el-input v-model="form.rule_id" placeholder="例如：BC-001" />
        </el-form-item>
        <el-form-item label="规则名称" prop="rule_name">
          <el-input v-model="form.rule_name" placeholder="请输入白名单规则名称" />
        </el-form-item>
        <el-form-item label="规则描述" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            placeholder="说明该白名单规则过滤的告警场景"
          />
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input
            v-model="form.remark"
            type="textarea"
            :rows="2"
            placeholder="可选：豁免原因、审批记录等"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <BatchBindProjectsDialog
      v-model="bindDialogVisible"
      :rules="bindTargetRules"
      :groups="groups"
      :default-mode="bindDefaultMode"
      @saved="handleBindSaved"
    />
  </el-drawer>
</template>

<script setup>
import { nextTick, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { buildCheckApi } from '@/api/buildCheck'
import BatchBindProjectsDialog from './BatchBindProjectsDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  groups: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'changed'])

const loading = ref(false)
const saving = ref(false)
const tableRef = ref()
const rulesList = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const search = ref('')
const selectedMap = ref(new Map())

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref()
const form = reactive({
  rule_id: '',
  rule_name: '',
  description: '',
  remark: '',
})

const formRules = {
  rule_id: [{ required: true, message: '请输入规则ID', trigger: 'blur' }],
  rule_name: [{ required: true, message: '请输入规则名称', trigger: 'blur' }],
}

const bindDialogVisible = ref(false)
const bindTargetRules = ref([])
const bindDefaultMode = ref('add')

function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString('zh-CN', { hour12: false })
}

async function syncTableSelection() {
  await nextTick()
  if (!tableRef.value) return
  rulesList.value.forEach((row) => {
    tableRef.value.toggleRowSelection(row, selectedMap.value.has(row.id))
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
  const next = new Map(selectedMap.value)
  if (selection.some((item) => item.id === row.id)) {
    next.set(row.id, row)
  } else {
    next.delete(row.id)
  }
  selectedMap.value = next
}

function handleSelectAll(selection) {
  const next = new Map(selectedMap.value)
  if (selection.length > 0) {
    rulesList.value.forEach((row) => next.set(row.id, row))
  } else {
    rulesList.value.forEach((row) => next.delete(row.id))
  }
  selectedMap.value = next
}

function clearSelection() {
  selectedMap.value = new Map()
  tableRef.value?.clearSelection()
}

function openCreate() {
  editingId.value = null
  form.rule_id = ''
  form.rule_name = ''
  form.description = ''
  form.remark = ''
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  form.rule_id = row.rule_id
  form.rule_name = row.rule_name
  form.description = row.description || ''
  form.remark = row.remark || ''
  dialogVisible.value = true
}

async function handleSave() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  saving.value = true
  try {
    const payload = {
      rule_id: form.rule_id.trim(),
      rule_name: form.rule_name.trim(),
      description: form.description,
      remark: form.remark,
    }
    if (editingId.value) {
      await buildCheckApi.whitelistRules.update(editingId.value, payload)
      ElMessage.success('白名单规则已更新')
    } else {
      await buildCheckApi.whitelistRules.create(payload)
      ElMessage.success('白名单规则已创建')
    }
    dialogVisible.value = false
    await fetchRules()
    emit('changed')
  } finally {
    saving.value = false
  }
}

async function handleDelete(id) {
  await buildCheckApi.whitelistRules.remove(id)
  ElMessage.success('白名单规则已删除')
  const next = new Map(selectedMap.value)
  next.delete(id)
  selectedMap.value = next
  if (rulesList.value.length === 1 && page.value > 1) {
    page.value -= 1
  }
  await fetchRules()
  emit('changed')
}

function openSingleBind(row) {
  bindTargetRules.value = [row]
  bindDefaultMode.value = 'add'
  bindDialogVisible.value = true
}

function openBatchBind(mode) {
  bindTargetRules.value = Array.from(selectedMap.value.values())
  bindDefaultMode.value = mode
  bindDialogVisible.value = true
}

async function handleBindSaved() {
  await fetchRules()
  emit('changed')
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      page.value = 1
      selectedMap.value = new Map()
      fetchRules()
    }
  },
)
</script>

<style scoped>
.drawer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  gap: 10px;
  flex-wrap: wrap;
}

.filters,
.actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
