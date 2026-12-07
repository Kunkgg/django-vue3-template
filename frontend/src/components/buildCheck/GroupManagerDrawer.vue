<template>
  <el-drawer
    :model-value="modelValue"
    title="组件分组管理（Group）"
    size="720px"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="drawer-toolbar">
      <div class="filters">
        <el-input
          v-model="search"
          placeholder="搜索组件名 / 大版本 / C版本..."
          clearable
          style="width: 260px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-button @click="handleSearch">查询</el-button>
      </div>
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon>
        <span>新建分组</span>
      </el-button>
    </div>

    <el-table v-loading="loading" :data="groups" stripe border style="width: 100%">
      <el-table-column prop="group_name" label="组件名" min-width="150" show-overflow-tooltip />
      <el-table-column prop="search_version" label="大版本号" width="110">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.search_version }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="c_version" label="C版本标识" width="110">
        <template #default="{ row }">
          <el-tag size="small" type="info" effect="plain">{{ row.c_version }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="project_count" label="关联工程" width="95" align="center" />
      <el-table-column label="操作" width="130" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
          <el-popconfirm title="确认删除该组件分组吗？" @confirm="handleDelete(row.id)">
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
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @current-change="fetchGroups"
        @size-change="handleSizeChange"
      />
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑组件分组' : '新建组件分组'"
      width="460px"
      append-to-body
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="96px">
        <el-form-item label="组件名" prop="group_name">
          <el-input v-model="form.group_name" placeholder="例如：core-kernel" />
        </el-form-item>
        <el-form-item label="大版本号" prop="search_version">
          <el-input v-model="form.search_version" placeholder="例如：V5.0" />
        </el-form-item>
        <el-form-item label="C版本标识" prop="c_version">
          <el-input v-model="form.c_version" placeholder="例如：C10" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </el-drawer>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { buildCheckApi } from '@/api/buildCheck'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'changed'])

const loading = ref(false)
const saving = ref(false)
const groups = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const search = ref('')

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref()
const form = reactive({
  group_name: '',
  search_version: '',
  c_version: '',
})

const rules = {
  group_name: [{ required: true, message: '请输入组件名', trigger: 'blur' }],
  search_version: [{ required: true, message: '请输入大版本号', trigger: 'blur' }],
  c_version: [{ required: true, message: '请输入 C 版本标识', trigger: 'blur' }],
}

async function fetchGroups() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (search.value.trim()) params.search = search.value.trim()
    const res = await buildCheckApi.groups.list(params)
    groups.value = res.results || []
    total.value = res.count || 0
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchGroups()
}

function handleSizeChange() {
  page.value = 1
  fetchGroups()
}

function openCreate() {
  editingId.value = null
  form.group_name = ''
  form.search_version = ''
  form.c_version = ''
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  form.group_name = row.group_name
  form.search_version = row.search_version
  form.c_version = row.c_version
  dialogVisible.value = true
}

async function handleSave() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  saving.value = true
  try {
    const payload = {
      group_name: form.group_name.trim(),
      search_version: form.search_version.trim(),
      c_version: form.c_version.trim(),
    }
    if (editingId.value) {
      await buildCheckApi.groups.update(editingId.value, payload)
      ElMessage.success('分组已更新')
    } else {
      await buildCheckApi.groups.create(payload)
      ElMessage.success('分组已创建')
    }
    dialogVisible.value = false
    await fetchGroups()
    emit('changed')
  } finally {
    saving.value = false
  }
}

async function handleDelete(id) {
  await buildCheckApi.groups.remove(id)
  ElMessage.success('分组已删除')
  if (groups.value.length === 1 && page.value > 1) {
    page.value -= 1
  }
  await fetchGroups()
  emit('changed')
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      page.value = 1
      fetchGroups()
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

.filters {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
