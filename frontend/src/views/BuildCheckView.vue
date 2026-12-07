<template>
  <el-card shadow="never">
    <div class="toolbar">
      <div class="filters">
        <el-input
          v-model="query.search"
          placeholder="搜索工程名 / 分支名 / 组件名..."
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
          <el-option v-for="ver in versionOptions" :key="ver" :label="ver" :value="ver" />
        </el-select>
        <el-button @click="handleSearch">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>

      <div class="actions">
        <el-button
          type="success"
          plain
          :disabled="selectedMap.size === 0"
          @click="openBatchBindRules"
        >
          批量配置白名单（{{ selectedMap.size }}）
        </el-button>
        <el-button v-if="selectedMap.size > 0" link type="danger" @click="clearSelection">
          清空勾选
        </el-button>
        <el-button @click="whitelistDrawerVisible = true">
          <el-icon><Tickets /></el-icon>
          <span>白名单规则管理</span>
        </el-button>
        <el-button @click="groupDrawerVisible = true">
          <el-icon><FolderOpened /></el-icon>
          <span>组件分组管理</span>
        </el-button>
        <el-button type="primary" @click="openCreateProject">
          <el-icon><Plus /></el-icon>
          <span>新建工程</span>
        </el-button>
      </div>
    </div>

    <el-table
      ref="tableRef"
      v-loading="loading"
      :data="projects"
      stripe
      border
      style="width: 100%"
      @select="handleSelectRow"
      @select-all="handleSelectAll"
    >
      <el-table-column type="selection" width="48" />
      <el-table-column prop="project_name" label="工程名称" min-width="200" show-overflow-tooltip />
      <el-table-column prop="branch_name" label="分支名称" width="140">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.branch_name }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="所属组件（Group）" min-width="160">
        <template #default="{ row }">
          <span>{{ row.group_detail?.group_name || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="大版本 / C版本" width="160">
        <template #default="{ row }">
          <el-tag size="small" effect="plain" style="margin-right: 6px">
            {{ row.group_detail?.search_version || '-' }}
          </el-tag>
          <el-tag size="small" type="info" effect="plain">
            {{ row.group_detail?.c_version || '-' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="已绑白名单" width="115" align="center">
        <template #default="{ row }">
          <el-button
            link
            :type="row.white_list_rule_count > 0 ? 'primary' : 'info'"
            size="small"
            @click="openSingleBindRules(row)"
          >
            {{ row.white_list_rule_count }} 条
          </el-button>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="210" fixed="right">
        <template #default="{ row }">
          <el-button link type="success" size="small" @click="openSingleBindRules(row)">
            配置白名单
          </el-button>
          <el-button link type="primary" size="small" @click="openEditProject(row)">编辑</el-button>
          <el-popconfirm title="确认删除该工程配置吗？" @confirm="handleDeleteProject(row.id)">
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
        @current-change="fetchProjects"
        @size-change="handleSizeChange"
      />
    </div>
  </el-card>

  <!-- 新建 / 编辑工程 -->
  <el-dialog
    v-model="projectDialogVisible"
    :title="editingProjectId ? '编辑工程' : '新建工程'"
    width="520px"
  >
    <el-form ref="projectFormRef" :model="projectForm" :rules="projectFormRules" label-width="92px">
      <el-form-item label="组件分组" prop="group">
        <div class="group-select-row">
          <el-select
            v-model="projectForm.group"
            placeholder="请选择关联的组件分组"
            filterable
            style="flex: 1"
          >
            <el-option
              v-for="g in allGroups"
              :key="g.id"
              :label="`${g.group_name} (${g.search_version} / ${g.c_version})`"
              :value="g.id"
            />
          </el-select>
          <el-button @click="groupDrawerVisible = true">管理分组</el-button>
        </div>
      </el-form-item>
      <el-form-item label="工程名称" prop="project_name">
        <el-input v-model="projectForm.project_name" placeholder="CodeCheck 工程名称" />
      </el-form-item>
      <el-form-item label="分支名称" prop="branch_name">
        <el-input v-model="projectForm.branch_name" placeholder="例如：main / release/v5" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="projectDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="savingProject" @click="handleSaveProject">保存</el-button>
    </template>
  </el-dialog>

  <!-- 页内组件分组管理抽屉 -->
  <GroupManagerDrawer v-model="groupDrawerVisible" @changed="handleGroupsChanged" />

  <!-- 页内白名单规则管理抽屉 -->
  <WhitelistManagerDrawer
    v-model="whitelistDrawerVisible"
    :groups="allGroups"
    @changed="fetchProjects"
  />

  <!-- 单工程 / 多工程 批量配置白名单弹窗 -->
  <BatchBindRulesDialog
    v-model="bindRulesDialogVisible"
    :projects="bindTargetProjects"
    @saved="fetchProjects"
  />
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { buildCheckApi } from '@/api/buildCheck'
import GroupManagerDrawer from '@/components/buildCheck/GroupManagerDrawer.vue'
import WhitelistManagerDrawer from '@/components/buildCheck/WhitelistManagerDrawer.vue'
import BatchBindRulesDialog from '@/components/buildCheck/BatchBindRulesDialog.vue'

const loading = ref(false)
const savingProject = ref(false)
const tableRef = ref()
const projects = ref([])
const allGroups = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const selectedMap = ref(new Map())

const query = reactive({
  search: '',
  group: '',
  search_version: '',
})

const versionOptions = computed(() =>
  Array.from(new Set(allGroups.value.map((g) => g.search_version).filter(Boolean))),
)

const projectDialogVisible = ref(false)
const editingProjectId = ref(null)
const projectFormRef = ref()
const projectForm = reactive({
  group: '',
  project_name: '',
  branch_name: '',
})

const projectFormRules = {
  group: [{ required: true, message: '请选择组件分组', trigger: 'change' }],
  project_name: [{ required: true, message: '请输入工程名称', trigger: 'blur' }],
  branch_name: [{ required: true, message: '请输入分支名称', trigger: 'blur' }],
}

const groupDrawerVisible = ref(false)
const whitelistDrawerVisible = ref(false)
const bindRulesDialogVisible = ref(false)
const bindTargetProjects = ref([])

async function fetchAllGroups() {
  allGroups.value = await buildCheckApi.groups.listAll()
}

async function syncTableSelection() {
  await nextTick()
  if (!tableRef.value) return
  projects.value.forEach((row) => {
    tableRef.value.toggleRowSelection(row, selectedMap.value.has(row.id))
  })
}

async function fetchProjects() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (query.search.trim()) params.search = query.search.trim()
    if (query.group) params.group = query.group
    if (query.search_version) params.search_version = query.search_version
    const res = await buildCheckApi.projects.list(params)
    projects.value = res.results || []
    total.value = res.count || 0

    // Keep cached objects in selectedMap fresh
    const next = new Map(selectedMap.value)
    projects.value.forEach((row) => {
      if (next.has(row.id)) {
        next.set(row.id, row)
      }
    })
    selectedMap.value = next

    await syncTableSelection()
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchProjects()
}

function resetFilters() {
  query.search = ''
  query.group = ''
  query.search_version = ''
  page.value = 1
  fetchProjects()
}

function handleSizeChange() {
  page.value = 1
  fetchProjects()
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
    projects.value.forEach((row) => next.set(row.id, row))
  } else {
    projects.value.forEach((row) => next.delete(row.id))
  }
  selectedMap.value = next
}

function clearSelection() {
  selectedMap.value = new Map()
  tableRef.value?.clearSelection()
}

function openCreateProject() {
  editingProjectId.value = null
  projectForm.group = ''
  projectForm.project_name = ''
  projectForm.branch_name = ''
  projectDialogVisible.value = true
}

function openEditProject(row) {
  editingProjectId.value = row.id
  projectForm.group = row.group
  projectForm.project_name = row.project_name
  projectForm.branch_name = row.branch_name
  projectDialogVisible.value = true
}

async function handleSaveProject() {
  const valid = await projectFormRef.value?.validate().catch(() => false)
  if (!valid) return
  savingProject.value = true
  try {
    const payload = {
      group: projectForm.group,
      project_name: projectForm.project_name.trim(),
      branch_name: projectForm.branch_name.trim(),
    }
    if (editingProjectId.value) {
      await buildCheckApi.projects.update(editingProjectId.value, payload)
      ElMessage.success('工程配置已更新')
    } else {
      await buildCheckApi.projects.create(payload)
      ElMessage.success('工程配置已创建')
    }
    projectDialogVisible.value = false
    await fetchProjects()
  } finally {
    savingProject.value = false
  }
}

async function handleDeleteProject(id) {
  await buildCheckApi.projects.remove(id)
  ElMessage.success('工程配置已删除')
  const next = new Map(selectedMap.value)
  next.delete(id)
  selectedMap.value = next
  if (projects.value.length === 1 && page.value > 1) {
    page.value -= 1
  }
  await fetchProjects()
}

function openSingleBindRules(row) {
  bindTargetProjects.value = [row]
  bindRulesDialogVisible.value = true
}

function openBatchBindRules() {
  bindTargetProjects.value = Array.from(selectedMap.value.values())
  bindRulesDialogVisible.value = true
}

async function handleGroupsChanged() {
  await fetchAllGroups()
  await fetchProjects()
}

onMounted(async () => {
  await fetchAllGroups()
  await fetchProjects()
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

.group-select-row {
  display: flex;
  width: 100%;
  gap: 8px;
}
</style>
