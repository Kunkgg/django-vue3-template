<template>
  <el-card shadow="never">
    <div class="toolbar">
      <div class="filters">
        <el-input
          v-model="query.search"
          placeholder="搜索标题或内容..."
          clearable
          style="width: 240px"
          @clear="fetchNotes"
          @keyup.enter="fetchNotes"
        />
        <el-select
          v-model="query.tag"
          placeholder="按标签筛选"
          clearable
          style="width: 150px"
          @change="fetchNotes"
        >
          <el-option label="prototype" value="prototype" />
          <el-option label="plugin" value="plugin" />
          <el-option label="guide" value="guide" />
          <el-option label="other" value="other" />
        </el-select>
        <el-button @click="fetchNotes">查询</el-button>
      </div>
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon>
        <span>新建笔记</span>
      </el-button>
    </div>

    <el-table v-loading="loading" :data="notes" stripe style="width: 100%">
      <el-table-column prop="title" label="标题" min-width="200">
        <template #default="{ row }">
          <el-tag v-if="row.is_pinned" size="small" type="warning" style="margin-right: 6px">
            置顶
          </el-tag>
          <span>{{ row.title }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="tag" label="标签" width="120">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.tag || '-' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="content" label="内容摘要" min-width="260" show-overflow-tooltip />
      <el-table-column label="更新时间" width="180">
        <template #default="{ row }">
          {{ formatTime(row.updated_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
          <el-popconfirm title="确认删除这条笔记吗？" @confirm="handleDelete(row.id)">
            <template #reference>
              <el-button link type="danger" size="small">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="dialogVisible" :title="editingId ? '编辑笔记' : '新建笔记'" width="520px">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="72px">
      <el-form-item label="标题" prop="title">
        <el-input v-model="form.title" placeholder="请输入笔记标题" />
      </el-form-item>
      <el-form-item label="标签" prop="tag">
        <el-select v-model="form.tag" allow-create filterable style="width: 100%">
          <el-option label="prototype" value="prototype" />
          <el-option label="plugin" value="plugin" />
          <el-option label="guide" value="guide" />
          <el-option label="other" value="other" />
        </el-select>
      </el-form-item>
      <el-form-item label="置顶">
        <el-switch v-model="form.is_pinned" />
      </el-form-item>
      <el-form-item label="内容" prop="content">
        <el-input
          v-model="form.content"
          type="textarea"
          :rows="5"
          placeholder="记录你的实验思路或插件试用结果..."
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { notesApi } from '@/api/notes'

const loading = ref(false)
const saving = ref(false)
const notes = ref([])

const query = reactive({
  search: '',
  tag: '',
})

const dialogVisible = ref(false)
const editingId = ref(null)
const formRef = ref()
const form = reactive({
  title: '',
  tag: 'prototype',
  is_pinned: false,
  content: '',
})

const rules = {
  title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
}

function formatTime(isoString) {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString('zh-CN', { hour12: false })
}

async function fetchNotes() {
  loading.value = true
  try {
    const params = {}
    if (query.search) params.search = query.search
    if (query.tag) params.tag = query.tag
    notes.value = await notesApi.list(params)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  form.title = ''
  form.tag = 'prototype'
  form.is_pinned = false
  form.content = ''
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  form.title = row.title
  form.tag = row.tag
  form.is_pinned = row.is_pinned
  form.content = row.content
  dialogVisible.value = true
}

async function handleSave() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const payload = {
      title: form.title,
      tag: form.tag,
      is_pinned: form.is_pinned,
      content: form.content,
    }
    if (editingId.value) {
      await notesApi.update(editingId.value, payload)
      ElMessage.success('已更新')
    } else {
      await notesApi.create(payload)
      ElMessage.success('已创建')
    }
    dialogVisible.value = false
    await fetchNotes()
  } finally {
    saving.value = false
  }
}

async function handleDelete(id) {
  await notesApi.remove(id)
  ElMessage.success('已删除')
  await fetchNotes()
}

onMounted(fetchNotes)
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
</style>
