<template>
  <div class="rule-base-page">
    <div class="top-bar">
      <div class="top-left">
        <el-select
          v-model="selectedVersion"
          placeholder="全部版本"
          clearable
          filterable
          style="width: 120px"
          @change="handleVersionChange"
        >
          <el-option v-for="v in versions" :key="v" :label="v" :value="v" />
        </el-select>
        <div class="metric-pill">
          总规则 <strong>{{ summary.total_rules }}</strong>
        </div>
        <div class="metric-pill pill-new">
          新规则 <strong>{{ summary.new_rules }}</strong>
        </div>
        <div v-if="summary.expiring_soon_rules > 0" class="metric-pill pill-soon">
          7天内过期 <strong>{{ summary.expiring_soon_rules }}</strong>
        </div>
        <div v-if="summary.expired_new_rules > 0" class="metric-pill pill-expired">
          已过期新规则 <strong>{{ summary.expired_new_rules }}</strong>
        </div>
      </div>
      <div class="top-right">
        <el-button
          v-if="summary.expired_new_rules > 0"
          size="small"
          type="warning"
          :loading="cleaning"
          @click="handleCleanupExpired"
        >
          一键清理已过期新规则（{{ summary.expired_new_rules }}）
        </el-button>
        <el-button size="small" @click="openCloneDialog()">
          <el-icon><CopyDocument /></el-icon>
          <span>跨版本克隆</span>
        </el-button>
        <el-button size="small" @click="openImportDialog">
          <el-icon><Upload /></el-icon>
          <span>CSV 导入</span>
        </el-button>
        <el-button size="small" :loading="exporting" @click="handleExportCsv">
          <el-icon><Download /></el-icon>
          <span>导出 CSV</span>
        </el-button>
        <el-button type="primary" size="small" @click="openCreateRule">
          <el-icon><Plus /></el-icon>
          <span>新建规则</span>
        </el-button>
      </div>
    </div>

    <div class="split-layout">
      <el-card shadow="never" class="sidebar-card">
        <div class="sidebar-header">
          <span class="sidebar-title">基线规则集 ({{ ruleSets.length }})</span>
          <el-input
            v-model="ruleSetSearch"
            placeholder="过滤规则集名称..."
            size="small"
            clearable
            @input="fetchRuleSets"
          />
        </div>
        <div v-loading="loadingRuleSets" class="ruleset-list">
          <div
            class="ruleset-item"
            :class="{ active: !selectedRuleSet }"
            @click="selectRuleSet(null)"
          >
            <div class="ruleset-name">全部规则集</div>
            <div class="ruleset-meta">
              <span>共 {{ summary.total_rules }} 条规则</span>
            </div>
          </div>

          <div
            v-for="item in ruleSets"
            :key="`${item.search_version}::${item.whitebox_rule_set_id}`"
            class="ruleset-item"
            :class="{
              active:
                selectedRuleSet &&
                selectedRuleSet.search_version === item.search_version &&
                selectedRuleSet.whitebox_rule_set_id === item.whitebox_rule_set_id,
            }"
            @click="selectRuleSet(item)"
          >
            <div class="ruleset-head">
              <span class="ruleset-name" :title="item.whitebox_rule_set_id">
                {{ item.whitebox_rule_set_id }}
              </span>
              <el-tag v-if="!selectedVersion" size="small" effect="plain">
                {{ item.search_version }}
              </el-tag>
            </div>
            <div class="ruleset-meta">
              <span>规则 {{ item.rule_count }}</span>
              <span v-if="item.new_rule_count > 0" class="meta-new">
                新 {{ item.new_rule_count }}
              </span>
              <span v-if="item.expired_new_rule_count > 0" class="meta-expired">
                过期 {{ item.expired_new_rule_count }}
              </span>
              <el-button link type="primary" size="small" @click.stop="jumpToProjects(item)">
                工程 {{ item.project_count }}
              </el-button>
            </div>
            <div class="ruleset-ops">
              <el-button link size="small" type="primary" @click.stop="openCloneDialog(item)">
                克隆
              </el-button>
              <el-button link size="small" type="danger" @click.stop="handleDeleteRuleSet(item)">
                删除
              </el-button>
            </div>
          </div>
          <el-empty v-if="!loadingRuleSets && ruleSets.length === 0" description="暂无规则集" />
        </div>
      </el-card>

      <el-card shadow="never" class="detail-card">
        <div class="detail-filters">
          <el-input
            v-model="query.search"
            placeholder="搜索规则ID / 规则名称 / 子规则名..."
            clearable
            style="width: 260px"
            @clear="handleSearch"
            @keyup.enter="handleSearch"
          />
          <el-select
            v-model="query.type"
            placeholder="规则类型"
            clearable
            style="width: 120px"
            @change="handleSearch"
          >
            <el-option label="新增规则 (new)" value="new" />
            <el-option label="常规规则" value="normal" />
          </el-select>
          <el-select
            v-model="query.expire_status"
            placeholder="超期状态"
            clearable
            style="width: 140px"
            @change="handleSearch"
          >
            <el-option label="生效中新规则" value="active_new" />
            <el-option label="7天内即将过期" value="expiring_soon" />
            <el-option label="已过期待清理" value="expired_new" />
          </el-select>
          <el-button type="primary" plain @click="handleSearch">查询</el-button>
          <el-button @click="resetDetailFilters">重置</el-button>
        </div>

        <div class="batch-bar">
          <div class="batch-info">
            <span>
              已勾选 <strong>{{ selectedIds.length }}</strong> 条
            </span>
            <el-divider direction="vertical" />
            <span>
              当前列表共 <strong>{{ total }}</strong> 条
            </span>
            <el-button
              v-if="selectedIds.length > 0"
              link
              type="danger"
              size="small"
              @click="clearSelection"
            >
              清空勾选
            </el-button>
          </div>
          <div class="batch-actions">
            <el-button size="small" type="success" plain @click="openBatchUpdateDialog">
              批量设/延期/清除 New
            </el-button>
            <el-button size="small" type="warning" plain @click="openBatchReplaceDialog">
              批量查找替换
            </el-button>
            <el-button size="small" type="danger" plain @click="openBatchDeleteDialog">
              批量删除
            </el-button>
          </div>
        </div>

        <el-table
          ref="tableRef"
          v-loading="loadingRules"
          :data="rules"
          stripe
          border
          size="small"
          style="width: 100%"
          @select="handleSelectRow"
          @select-all="handleSelectAll"
        >
          <el-table-column type="selection" width="44" />
          <el-table-column prop="search_version" label="版本" width="76">
            <template #default="{ row }">
              <el-tag size="small" effect="plain">{{ row.search_version }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column
            prop="whitebox_rule_set_id"
            label="规则集"
            min-width="140"
            show-overflow-tooltip
          />
          <el-table-column prop="rule_id" label="规则 ID" min-width="160" show-overflow-tooltip />
          <el-table-column
            prop="rule_name"
            label="规则名称"
            min-width="140"
            show-overflow-tooltip
          />
          <el-table-column
            prop="sub_rule_name"
            label="子规则名"
            min-width="160"
            show-overflow-tooltip
          />
          <el-table-column label="类型 / 超期时间" min-width="200">
            <template #default="{ row }">
              <template v-if="row.type === 'new'">
                <el-tag size="small" :type="isExpired(row.new_rule_expire) ? 'danger' : 'warning'">
                  {{ isExpired(row.new_rule_expire) ? 'new (已过期)' : 'new' }}
                </el-tag>
                <span class="expire-text">{{ formatDateTime(row.new_rule_expire) }}</span>
              </template>
              <span v-else class="muted-text">常规</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="110" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openEditRule(row)"
                >编辑</el-button
              >
              <el-popconfirm
                title="确认删除该基线规则吗？"
                @confirm="handleDeleteRule(row.auto_id)"
              >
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
            :page-sizes="[20, 50, 100, 200]"
            layout="total, sizes, prev, pager, next, jumper"
            @current-change="fetchRules"
            @size-change="handleSizeChange"
          />
        </div>
      </el-card>
    </div>

    <el-dialog
      v-model="ruleDialogVisible"
      :title="editingRuleId ? '编辑基线规则' : '新建基线规则'"
      width="560px"
    >
      <el-form ref="ruleFormRef" :model="ruleForm" :rules="ruleFormRules" label-width="110px">
        <el-form-item label="版本" prop="search_version">
          <el-select
            v-model="ruleForm.search_version"
            filterable
            allow-create
            default-first-option
            style="width: 100%"
          >
            <el-option v-for="v in versions" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="基线规则集" prop="whitebox_rule_set_id">
          <el-select
            v-model="ruleForm.whitebox_rule_set_id"
            filterable
            allow-create
            default-first-option
            placeholder="如 27B_HERT"
            style="width: 100%"
          >
            <el-option v-for="rs in ruleSetNameOptions" :key="rs" :label="rs" :value="rs" />
          </el-select>
        </el-form-item>
        <el-form-item label="规则 ID" prop="rule_id">
          <el-input v-model="ruleForm.rule_id" placeholder="用于缺失规则检查的 rule_id" />
        </el-form-item>
        <el-form-item label="规则名称" prop="rule_name">
          <el-input v-model="ruleForm.rule_name" placeholder="如 G.MEM.01" />
        </el-form-item>
        <el-form-item label="子规则名">
          <el-input v-model="ruleForm.sub_rule_name" placeholder="可选" />
        </el-form-item>
        <el-form-item label="新增规则标志">
          <el-switch
            v-model="ruleForm.is_new"
            active-text="new（告警分开展示与提单）"
            inactive-text="常规"
          />
        </el-form-item>
        <el-form-item v-if="ruleForm.is_new" label="超期时间">
          <el-date-picker
            v-model="ruleForm.new_rule_expire"
            type="datetime"
            placeholder="选择新规则自动清理时间"
            value-format="YYYY-MM-DDTHH:mm:ssZ"
            style="width: 100%"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="ruleDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitRule">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchUpdateVisible" title="批量管理基线规则" width="580px">
      <el-form label-width="110px">
        <el-form-item label="作用范围">
          <el-radio-group v-model="batchUpdateForm.scope">
            <el-radio value="ids" :disabled="selectedIds.length === 0">
              已勾选行（{{ selectedIds.length }} 条）
            </el-radio>
            <el-radio value="filter">当前筛选全部命中行（{{ total }} 条）</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="操作类型">
          <el-radio-group v-model="batchUpdateForm.action">
            <el-radio value="set_new">标记为 new</el-radio>
            <el-radio value="extend_expire">延期超期时间</el-radio>
            <el-radio value="clear_new">清除 new 标志</el-radio>
            <el-radio value="set_rule_set">调整所属规则集</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="batchUpdateForm.action === 'set_new'" label="超期时间">
          <el-date-picker
            v-model="batchUpdateForm.new_rule_expire"
            type="datetime"
            placeholder="选择超期时间"
            value-format="YYYY-MM-DDTHH:mm:ssZ"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item v-if="batchUpdateForm.action === 'extend_expire'" label="延后天数">
          <el-input-number v-model="batchUpdateForm.extend_days" :min="1" :max="365" />
          <span class="unit-tip">天（在当前超期时间或当前时间基础上顺延）</span>
        </el-form-item>
        <el-form-item v-if="batchUpdateForm.action === 'set_rule_set'" label="目标规则集">
          <el-input
            v-model="batchUpdateForm.whitebox_rule_set_id"
            placeholder="输入目标 whitebox_rule_set_id"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchUpdateVisible = false">取消</el-button>
        <el-button type="primary" :loading="batchSubmitting" @click="submitBatchUpdate">
          确认执行
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchReplaceVisible" title="批量子字符串查找替换（基线规则）" width="780px">
      <el-form label-width="92px">
        <el-form-item label="作用范围">
          <el-radio-group v-model="batchReplaceForm.scope" @change="replacePreview = null">
            <el-radio value="ids" :disabled="selectedIds.length === 0">
              已勾选行（{{ selectedIds.length }} 条）
            </el-radio>
            <el-radio value="filter">当前筛选全部命中行（{{ total }} 条）</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="替换规则">
          <div class="replace-rule-list">
            <div
              v-for="(rule, idx) in batchReplaceForm.replacements"
              :key="idx"
              class="replace-rule-row"
            >
              <el-select v-model="rule.field" style="width: 180px" @change="replacePreview = null">
                <el-option
                  v-for="f in ruleReplaceableFields"
                  :key="f.value"
                  :label="f.label"
                  :value="f.value"
                />
              </el-select>
              <el-input v-model="rule.find" placeholder="查找子串" style="flex: 1" />
              <span class="arrow-sep">→</span>
              <el-input v-model="rule.replace" placeholder="替换为" style="flex: 1" />
              <el-button
                link
                type="danger"
                :disabled="batchReplaceForm.replacements.length <= 1"
                @click="batchReplaceForm.replacements.splice(idx, 1)"
              >
                删除
              </el-button>
            </div>
            <el-button
              size="small"
              plain
              @click="
                batchReplaceForm.replacements.push({ field: 'rule_name', find: '', replace: '' })
              "
            >
              + 添加替换规则
            </el-button>
          </div>
        </el-form-item>
      </el-form>
      <div v-if="replacePreview" class="preview-box">
        <el-alert
          :title="`范围内共 ${replacePreview.matched_count} 条，预计修改 ${replacePreview.changed_count} 条`"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 10px"
        />
        <el-table :data="replacePreview.previews" size="small" border max-height="220">
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column prop="label" label="规则 ID" width="160" />
          <el-table-column label="变更对比">
            <template #default="{ row }">
              <div v-for="(diff, field) in row.changes" :key="field" class="diff-line">
                <el-tag size="small" type="info">{{ field }}</el-tag>
                <span class="diff-before">{{ diff.before }}</span>
                <span class="arrow-sep">→</span>
                <span class="diff-after">{{ diff.after }}</span>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <el-button @click="batchReplaceVisible = false">取消</el-button>
        <el-button :loading="replaceLoading" @click="runBatchReplace(true)">预览变更</el-button>
        <el-button type="primary" :loading="replaceLoading" @click="runBatchReplace(false)">
          确认替换
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="cloneDialogVisible" title="跨版本 / 跨规则集克隆" width="760px">
      <el-form label-width="120px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="源版本" required>
              <el-select v-model="cloneForm.source_search_version" filterable style="width: 100%">
                <el-option v-for="v in versions" :key="v" :label="v" :value="v" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="目标版本" required>
              <el-input v-model="cloneForm.target_search_version" placeholder="如 28B" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="源规则集">
              <el-input
                v-model="cloneForm.source_rule_set_id"
                clearable
                placeholder="留空则克隆整个源版本"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="目标规则集名">
              <el-input
                v-model="cloneForm.target_rule_set_id"
                clearable
                placeholder="克隆单个规则集时可直接指定新名"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="保留 new 标志">
          <el-switch v-model="cloneForm.keep_new_flag" />
        </el-form-item>
        <el-form-item label="规则集名替换">
          <div class="replace-rule-row" style="width: 100%">
            <el-input v-model="cloneForm.find_prefix" placeholder="查找子串（如 27B_）" />
            <span class="arrow-sep">→</span>
            <el-input v-model="cloneForm.replace_prefix" placeholder="替换为（如 28B_）" />
          </div>
        </el-form-item>
      </el-form>
      <div v-if="clonePreview" class="preview-box">
        <el-alert
          :title="`将克隆 ${clonePreview.source_count} 条规则到 ${cloneForm.target_search_version}`"
          type="success"
          :closable="false"
          show-icon
          style="margin-bottom: 10px"
        />
        <el-table :data="clonePreview.previews" size="small" border max-height="220">
          <el-table-column label="规则集 (前 → 后)" min-width="200">
            <template #default="{ row }">
              <span>{{ row.before.whitebox_rule_set_id }}</span>
              <span class="arrow-sep">→</span>
              <strong class="diff-after">{{ row.after.whitebox_rule_set_id }}</strong>
            </template>
          </el-table-column>
          <el-table-column prop="after.rule_id" label="规则 ID" min-width="150" />
          <el-table-column label="类型" width="80">
            <template #default="{ row }">
              {{ row.after.type || '常规' }}
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <el-button @click="cloneDialogVisible = false">取消</el-button>
        <el-button :loading="cloneLoading" @click="runClone(true)">预览克隆</el-button>
        <el-button type="primary" :loading="cloneLoading" @click="runClone(false)">
          确认克隆
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchDeleteVisible" title="批量删除基线规则" width="520px">
      <el-form label-width="92px">
        <el-form-item label="删除范围">
          <el-radio-group v-model="batchDeleteScope">
            <el-radio value="ids" :disabled="selectedIds.length === 0">
              已勾选行（{{ selectedIds.length }} 条）
            </el-radio>
            <el-radio value="filter">当前筛选全部命中行（{{ total }} 条）</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchDeleteVisible = false">取消</el-button>
        <el-button type="danger" :loading="batchSubmitting" @click="submitBatchDelete">
          确认删除
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importDialogVisible" title="CSV 批量导入基线规则" width="560px">
      <div class="import-body">
        <p class="import-tip">
          请按模板列头准备 UTF-8 编码 CSV 文件，<code>type</code> 支持空值或 <code>new</code>。
        </p>
        <el-button
          size="small"
          link
          type="primary"
          @click="codeQualityApi.rules.downloadTemplate()"
        >
          下载导入模板 (CSV)
        </el-button>
        <div class="file-picker">
          <input
            ref="importFileInput"
            type="file"
            accept=".csv,text/csv"
            @change="onImportFileChange"
          />
        </div>
        <div v-if="importResult">
          <el-alert
            :title="`成功导入 ${importResult.created_count} 条，失败 ${importResult.error_count} 条`"
            :type="importResult.error_count > 0 ? 'warning' : 'success'"
            :closable="false"
            show-icon
          />
          <ul v-if="importResult.errors.length" class="error-list">
            <li v-for="err in importResult.errors" :key="`${err.row}-${err.error}`">
              第 {{ err.row }} 行：{{ err.error }}
            </li>
          </ul>
        </div>
      </div>
      <template #footer>
        <el-button @click="importDialogVisible = false">关闭</el-button>
        <el-button
          type="primary"
          :disabled="!selectedImportFile"
          :loading="importing"
          @click="submitImportCsv"
        >
          开始导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { codeQualityApi } from '@/api/codeQuality'

const route = useRoute()
const router = useRouter()

const selectedVersion = ref('')
const versions = ref([])
const summary = reactive({
  total_rules: 0,
  new_rules: 0,
  expired_new_rules: 0,
  expiring_soon_rules: 0,
})

const ruleSetSearch = ref('')
const loadingRuleSets = ref(false)
const ruleSets = ref([])
const selectedRuleSet = ref(null)

const loadingRules = ref(false)
const rules = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const tableRef = ref(null)
const selectedMap = reactive(new Map())
const selectedIds = computed(() => Array.from(selectedMap.keys()))

const cleaning = ref(false)
const exporting = ref(false)
const submitting = ref(false)
const batchSubmitting = ref(false)

const query = reactive({
  search: '',
  type: '',
  expire_status: '',
})

const ruleReplaceableFields = [
  { label: '版本 (search_version)', value: 'search_version' },
  { label: '基线规则集 (whitebox_rule_set_id)', value: 'whitebox_rule_set_id' },
  { label: '规则名称 (rule_name)', value: 'rule_name' },
  { label: '子规则名 (sub_rule_name)', value: 'sub_rule_name' },
  { label: '规则 ID (rule_id)', value: 'rule_id' },
]

function isExpired(iso) {
  if (!iso) return false
  return new Date(iso).getTime() <= Date.now()
}

function formatDateTime(iso) {
  if (!iso) return '未设超期时间'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', { hour12: false })
}

function buildRuleFilterParams() {
  const params = {}
  const ver = selectedRuleSet.value?.search_version || selectedVersion.value
  if (ver) params.search_version = ver
  if (selectedRuleSet.value?.whitebox_rule_set_id) {
    params.whitebox_rule_set_id = selectedRuleSet.value.whitebox_rule_set_id
  }
  if (query.search.trim()) params.search = query.search.trim()
  if (query.type) params.type = query.type
  if (query.expire_status) params.expire_status = query.expire_status
  return params
}

async function fetchFilterOptions() {
  const data = await codeQualityApi.rules.filterOptions(
    selectedVersion.value ? { search_version: selectedVersion.value } : {},
  )
  versions.value = data.search_versions || []
  Object.assign(
    summary,
    data.summary || { total_rules: 0, new_rules: 0, expired_new_rules: 0, expiring_soon_rules: 0 },
  )
}

async function fetchRuleSets() {
  loadingRuleSets.value = true
  try {
    const params = {}
    if (selectedVersion.value) params.search_version = selectedVersion.value
    if (ruleSetSearch.value.trim()) params.search = ruleSetSearch.value.trim()
    ruleSets.value = await codeQualityApi.rules.ruleSets(params)
  } finally {
    loadingRuleSets.value = false
  }
}

async function fetchRules() {
  loadingRules.value = true
  try {
    const data = await codeQualityApi.rules.list({
      ...buildRuleFilterParams(),
      page: page.value,
      page_size: pageSize.value,
    })
    rules.value = data.results || []
    total.value = data.count || 0
    await nextTick()
    restoreSelection()
  } finally {
    loadingRules.value = false
  }
}

function restoreSelection() {
  if (!tableRef.value) return
  rules.value.forEach((row) => {
    tableRef.value.toggleRowSelection(row, selectedMap.has(row.auto_id))
  })
}

function handleSelectRow(selection, row) {
  const exists = selection.some((item) => item.auto_id === row.auto_id)
  if (exists) selectedMap.set(row.auto_id, row)
  else selectedMap.delete(row.auto_id)
}

function handleSelectAll(selection) {
  if (selection.length > 0) {
    rules.value.forEach((row) => selectedMap.set(row.auto_id, row))
  } else {
    rules.value.forEach((row) => selectedMap.delete(row.auto_id))
  }
}

function clearSelection() {
  selectedMap.clear()
  tableRef.value?.clearSelection()
}

async function refreshAll() {
  await Promise.all([fetchFilterOptions(), fetchRuleSets(), fetchRules()])
}

function handleVersionChange() {
  selectedRuleSet.value = null
  page.value = 1
  clearSelection()
  refreshAll()
}

function selectRuleSet(item) {
  selectedRuleSet.value = item
  page.value = 1
  clearSelection()
  fetchRules()
}

function handleSearch() {
  page.value = 1
  fetchRules()
}

function resetDetailFilters() {
  query.search = ''
  query.type = ''
  query.expire_status = ''
  page.value = 1
  fetchRules()
}

function handleSizeChange() {
  page.value = 1
  fetchRules()
}

function jumpToProjects(item) {
  router.push({
    path: '/code-quality/projects',
    query: {
      search_version: item.search_version,
      whitebox_rule_set_id: item.whitebox_rule_set_id,
    },
  })
}

async function handleCleanupExpired() {
  cleaning.value = true
  try {
    const payload = {
      search_version: selectedVersion.value || '',
      dry_run: true,
    }
    const pre = await codeQualityApi.rules.cleanupExpired(payload)
    if (pre.matched_count === 0) {
      ElMessage.info('当前没有已过期的新规则')
      return
    }
    await ElMessageBox.confirm(
      `将把 ${pre.matched_count} 条已超过 new_rule_expire 的规则的 type 标志置为空，确认执行？`,
      '清理过期新规则',
      { type: 'warning' },
    )
    const res = await codeQualityApi.rules.cleanupExpired({ ...payload, dry_run: false })
    ElMessage.success(`已清理 ${res.cleaned_count} 条过期新规则`)
    await refreshAll()
  } catch (err) {
    if (err !== 'cancel') throw err
  } finally {
    cleaning.value = false
  }
}

const ruleDialogVisible = ref(false)
const editingRuleId = ref(null)
const ruleFormRef = ref(null)
const ruleForm = reactive({
  search_version: '',
  whitebox_rule_set_id: '',
  rule_id: '',
  rule_name: '',
  sub_rule_name: '',
  is_new: false,
  new_rule_expire: null,
})

const ruleFormRules = {
  search_version: [{ required: true, message: '请填写版本', trigger: 'change' }],
  whitebox_rule_set_id: [{ required: true, message: '请填写规则集名称', trigger: 'change' }],
  rule_id: [{ required: true, message: '请填写规则 ID', trigger: 'blur' }],
  rule_name: [{ required: true, message: '请填写规则名称', trigger: 'blur' }],
}

const ruleSetNameOptions = computed(() => {
  const source = ruleForm.search_version
    ? ruleSets.value.filter((item) => item.search_version === ruleForm.search_version)
    : ruleSets.value
  return Array.from(new Set(source.map((item) => item.whitebox_rule_set_id).filter(Boolean))).sort()
})

function openCreateRule() {
  editingRuleId.value = null
  ruleForm.search_version = selectedRuleSet.value?.search_version || selectedVersion.value || ''
  ruleForm.whitebox_rule_set_id = selectedRuleSet.value?.whitebox_rule_set_id || ''
  ruleForm.rule_id = ''
  ruleForm.rule_name = ''
  ruleForm.sub_rule_name = ''
  ruleForm.is_new = false
  ruleForm.new_rule_expire = null
  ruleDialogVisible.value = true
}

function openEditRule(row) {
  editingRuleId.value = row.auto_id
  ruleForm.search_version = row.search_version
  ruleForm.whitebox_rule_set_id = row.whitebox_rule_set_id
  ruleForm.rule_id = row.rule_id
  ruleForm.rule_name = row.rule_name
  ruleForm.sub_rule_name = row.sub_rule_name || ''
  ruleForm.is_new = row.type === 'new'
  ruleForm.new_rule_expire = row.new_rule_expire || null
  ruleDialogVisible.value = true
}

async function submitRule() {
  await ruleFormRef.value.validate()
  submitting.value = true
  try {
    const payload = {
      search_version: ruleForm.search_version,
      whitebox_rule_set_id: ruleForm.whitebox_rule_set_id,
      rule_id: ruleForm.rule_id,
      rule_name: ruleForm.rule_name,
      sub_rule_name: ruleForm.sub_rule_name,
      type: ruleForm.is_new ? 'new' : '',
      new_rule_expire: ruleForm.is_new ? ruleForm.new_rule_expire : null,
    }
    if (editingRuleId.value) {
      await codeQualityApi.rules.update(editingRuleId.value, payload)
      ElMessage.success('基线规则已更新')
    } else {
      await codeQualityApi.rules.create(payload)
      ElMessage.success('基线规则已创建')
    }
    ruleDialogVisible.value = false
    await refreshAll()
  } finally {
    submitting.value = false
  }
}

async function handleDeleteRule(autoId) {
  await codeQualityApi.rules.remove(autoId)
  selectedMap.delete(autoId)
  ElMessage.success('已删除')
  await refreshAll()
}

async function handleDeleteRuleSet(item) {
  const payload = {
    scope: 'filter',
    filters: {
      search_version: item.search_version,
      whitebox_rule_set_id: item.whitebox_rule_set_id,
    },
    dry_run: true,
  }
  const pre = await codeQualityApi.rules.batchDelete(payload)
  const warnText =
    pre.affected_project_count > 0
      ? `注意：当前有 ${pre.affected_project_count} 个工程引用了该规则集！删除后这些工程将被标为缺失规则集。`
      : '当前无工程引用该规则集。'
  try {
    await ElMessageBox.confirm(
      `确认删除规则集 ${item.whitebox_rule_set_id}（${item.search_version}）下的全部 ${pre.matched_count} 条规则吗？${warnText}`,
      '删除规则集确认',
      { type: 'error' },
    )
    const res = await codeQualityApi.rules.batchDelete({ ...payload, dry_run: false })
    ElMessage.success(`已删除 ${res.deleted_count} 条规则`)
    if (
      selectedRuleSet.value &&
      selectedRuleSet.value.whitebox_rule_set_id === item.whitebox_rule_set_id
    ) {
      selectedRuleSet.value = null
    }
    await refreshAll()
  } catch (err) {
    if (err !== 'cancel') throw err
  }
}

const batchUpdateVisible = ref(false)
const batchUpdateForm = reactive({
  scope: 'ids',
  action: 'set_new',
  new_rule_expire: null,
  extend_days: 30,
  whitebox_rule_set_id: '',
})

function openBatchUpdateDialog() {
  batchUpdateForm.scope = selectedIds.value.length > 0 ? 'ids' : 'filter'
  batchUpdateForm.action = 'set_new'
  batchUpdateForm.new_rule_expire = null
  batchUpdateForm.extend_days = 30
  batchUpdateForm.whitebox_rule_set_id = ''
  batchUpdateVisible.value = true
}

async function submitBatchUpdate() {
  batchSubmitting.value = true
  try {
    const payload = {
      scope: batchUpdateForm.scope,
      ids: batchUpdateForm.scope === 'ids' ? selectedIds.value : [],
      filters: batchUpdateForm.scope === 'filter' ? buildRuleFilterParams() : {},
      action: batchUpdateForm.action,
      dry_run: false,
    }
    if (batchUpdateForm.action === 'set_new') {
      payload.new_rule_expire = batchUpdateForm.new_rule_expire
    } else if (batchUpdateForm.action === 'extend_expire') {
      payload.extend_days = batchUpdateForm.extend_days
    } else if (batchUpdateForm.action === 'set_rule_set') {
      payload.whitebox_rule_set_id = batchUpdateForm.whitebox_rule_set_id.trim()
    }
    const pre = await codeQualityApi.rules.batchUpdate({ ...payload, dry_run: true })
    if (pre.matched_count === 0) {
      ElMessage.warning('未命中任何规则记录')
      return
    }
    await ElMessageBox.confirm(`确认批量更新 ${pre.matched_count} 条规则吗？`, '批量操作确认', {
      type: 'warning',
    })
    const res = await codeQualityApi.rules.batchUpdate(payload)
    ElMessage.success(`已更新 ${res.updated_count} 条规则`)
    batchUpdateVisible.value = false
    clearSelection()
    await refreshAll()
  } catch (err) {
    if (err !== 'cancel') throw err
  } finally {
    batchSubmitting.value = false
  }
}

const batchReplaceVisible = ref(false)
const replaceLoading = ref(false)
const replacePreview = ref(null)
const batchReplaceForm = reactive({
  scope: 'filter',
  replacements: [{ field: 'whitebox_rule_set_id', find: '', replace: '' }],
})

function openBatchReplaceDialog() {
  batchReplaceForm.scope = selectedIds.value.length > 0 ? 'ids' : 'filter'
  batchReplaceForm.replacements = [{ field: 'whitebox_rule_set_id', find: '', replace: '' }]
  replacePreview.value = null
  batchReplaceVisible.value = true
}

async function runBatchReplace(dryRun) {
  const validRules = batchReplaceForm.replacements.filter((r) => r.field && r.find)
  if (!validRules.length) {
    ElMessage.warning('请填写查找内容')
    return
  }
  replaceLoading.value = true
  try {
    const payload = {
      scope: batchReplaceForm.scope,
      ids: batchReplaceForm.scope === 'ids' ? selectedIds.value : [],
      filters: batchReplaceForm.scope === 'filter' ? buildRuleFilterParams() : {},
      replacements: validRules,
      dry_run: dryRun,
    }
    if (dryRun) {
      replacePreview.value = await codeQualityApi.rules.batchReplace(payload)
      return
    }
    const pre = await codeQualityApi.rules.batchReplace({ ...payload, dry_run: true })
    replacePreview.value = pre
    if (pre.changed_count === 0) {
      ElMessage.info('没有需要替换的记录')
      return
    }
    await ElMessageBox.confirm(`确认替换 ${pre.changed_count} 条规则记录？`, '确认批量替换', {
      type: 'warning',
    })
    const res = await codeQualityApi.rules.batchReplace(payload)
    ElMessage.success(`已替换 ${res.updated_count} 条规则`)
    batchReplaceVisible.value = false
    clearSelection()
    await refreshAll()
  } catch (err) {
    if (err !== 'cancel') throw err
  } finally {
    replaceLoading.value = false
  }
}

const cloneDialogVisible = ref(false)
const cloneLoading = ref(false)
const clonePreview = ref(null)
const cloneForm = reactive({
  source_search_version: '',
  target_search_version: '',
  source_rule_set_id: '',
  target_rule_set_id: '',
  keep_new_flag: true,
  find_prefix: '',
  replace_prefix: '',
})

function openCloneDialog(item = null) {
  cloneForm.source_search_version =
    item?.search_version || selectedVersion.value || versions.value[0] || ''
  cloneForm.target_search_version = ''
  cloneForm.source_rule_set_id = item?.whitebox_rule_set_id || ''
  cloneForm.target_rule_set_id = ''
  cloneForm.keep_new_flag = true
  cloneForm.find_prefix = cloneForm.source_search_version
    ? `${cloneForm.source_search_version}_`
    : ''
  cloneForm.replace_prefix = ''
  clonePreview.value = null
  cloneDialogVisible.value = true
}

async function runClone(dryRun) {
  if (!cloneForm.source_search_version || !cloneForm.target_search_version.trim()) {
    ElMessage.warning('请填写源版本和目标版本')
    return
  }
  cloneLoading.value = true
  try {
    const replacements = []
    if (cloneForm.find_prefix) {
      replacements.push({
        field: 'whitebox_rule_set_id',
        find: cloneForm.find_prefix,
        replace: cloneForm.replace_prefix || '',
      })
    }
    const payload = {
      source_search_version: cloneForm.source_search_version,
      target_search_version: cloneForm.target_search_version.trim(),
      source_rule_set_id: cloneForm.source_rule_set_id.trim(),
      target_rule_set_id: cloneForm.target_rule_set_id.trim(),
      replacements,
      keep_new_flag: cloneForm.keep_new_flag,
      dry_run: dryRun,
    }
    if (dryRun) {
      clonePreview.value = await codeQualityApi.rules.clone(payload)
      return
    }
    const pre = await codeQualityApi.rules.clone({ ...payload, dry_run: true })
    clonePreview.value = pre
    if (pre.source_count === 0) {
      ElMessage.warning('源范围内没有规则可克隆')
      return
    }
    await ElMessageBox.confirm(
      `确认克隆 ${pre.source_count} 条规则到版本 ${payload.target_search_version} 吗？`,
      '确认克隆',
      { type: 'warning' },
    )
    const res = await codeQualityApi.rules.clone(payload)
    ElMessage.success(`已克隆 ${res.created_count} 条规则`)
    cloneDialogVisible.value = false
    selectedVersion.value = payload.target_search_version
    selectedRuleSet.value = null
    await refreshAll()
  } catch (err) {
    if (err !== 'cancel') throw err
  } finally {
    cloneLoading.value = false
  }
}

const batchDeleteVisible = ref(false)
const batchDeleteScope = ref('ids')

function openBatchDeleteDialog() {
  batchDeleteScope.value = selectedIds.value.length > 0 ? 'ids' : 'filter'
  batchDeleteVisible.value = true
}

async function submitBatchDelete() {
  batchSubmitting.value = true
  try {
    const payload = {
      scope: batchDeleteScope.value,
      ids: batchDeleteScope.value === 'ids' ? selectedIds.value : [],
      filters: batchDeleteScope.value === 'filter' ? buildRuleFilterParams() : {},
      dry_run: false,
    }
    const pre = await codeQualityApi.rules.batchDelete({ ...payload, dry_run: true })
    if (pre.matched_count === 0) {
      ElMessage.warning('未命中任何规则')
      return
    }
    await ElMessageBox.confirm(
      `确认删除 ${pre.matched_count} 条基线规则吗？（涉及 ${pre.affected_project_count} 个关联工程）`,
      '确认批量删除',
      { type: 'error' },
    )
    const res = await codeQualityApi.rules.batchDelete(payload)
    ElMessage.success(`已删除 ${res.deleted_count} 条规则`)
    batchDeleteVisible.value = false
    clearSelection()
    await refreshAll()
  } catch (err) {
    if (err !== 'cancel') throw err
  } finally {
    batchSubmitting.value = false
  }
}

const importDialogVisible = ref(false)
const importing = ref(false)
const importFileInput = ref(null)
const selectedImportFile = ref(null)
const importResult = ref(null)

function openImportDialog() {
  selectedImportFile.value = null
  importResult.value = null
  if (importFileInput.value) importFileInput.value.value = ''
  importDialogVisible.value = true
}

function onImportFileChange(event) {
  selectedImportFile.value = event.target.files?.[0] || null
  importResult.value = null
}

async function submitImportCsv() {
  if (!selectedImportFile.value) return
  importing.value = true
  try {
    importResult.value = await codeQualityApi.rules.importCsv(selectedImportFile.value)
    if (importResult.value.created_count > 0) {
      await refreshAll()
    }
  } finally {
    importing.value = false
  }
}

async function handleExportCsv() {
  exporting.value = true
  try {
    await codeQualityApi.rules.exportCsv(buildRuleFilterParams())
  } finally {
    exporting.value = false
  }
}

onMounted(async () => {
  if (route.query.search_version) {
    selectedVersion.value = String(route.query.search_version)
  }
  await Promise.all([fetchFilterOptions(), fetchRuleSets()])
  if (route.query.whitebox_rule_set_id) {
    const targetRs = String(route.query.whitebox_rule_set_id)
    const matched = ruleSets.value.find((item) => item.whitebox_rule_set_id === targetRs)
    if (matched) {
      selectedRuleSet.value = matched
    } else {
      selectedRuleSet.value = {
        search_version: selectedVersion.value,
        whitebox_rule_set_id: targetRs,
      }
    }
  }
  await fetchRules()
})
</script>

<style scoped>
.rule-base-page {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  background: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 10px 14px;
}

.top-left,
.top-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.metric-pill {
  font-size: 13px;
  padding: 4px 10px;
  border-radius: 4px;
  background: #f3f4f6;
  color: #374151;
}

.pill-new {
  background: #eff6ff;
  color: #2563eb;
}

.pill-soon {
  background: #fffbeb;
  color: #d97706;
}

.pill-expired {
  background: #fef2f2;
  color: #dc2626;
}

.split-layout {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 12px;
  align-items: start;
}

.sidebar-header {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
}

.sidebar-title {
  font-size: 14px;
  font-weight: 600;
  color: #1f2937;
}

.ruleset-list {
  max-height: calc(100vh - 250px);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ruleset-item {
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 8px 10px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.ruleset-item:hover {
  border-color: #93c5fd;
  background: #f8fafc;
}

.ruleset-item.active {
  border-color: #409eff;
  background: #ecf5ff;
}

.ruleset-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.ruleset-name {
  font-weight: 600;
  font-size: 13px;
  color: #1f2937;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ruleset-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
  font-size: 12px;
  color: #6b7280;
}

.meta-new {
  color: #2563eb;
}

.meta-expired {
  color: #dc2626;
  font-weight: 600;
}

.ruleset-ops {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
  margin-top: 2px;
}

.detail-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.batch-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 8px 12px;
  margin-bottom: 12px;
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 4px;
  font-size: 13px;
}

.batch-info,
.batch-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.expire-text {
  margin-left: 6px;
  font-size: 12px;
  color: #4b5563;
}

.muted-text {
  color: #9ca3af;
  font-size: 12px;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.unit-tip {
  margin-left: 8px;
  font-size: 12px;
  color: #6b7280;
}

.replace-rule-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.replace-rule-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.arrow-sep {
  color: #9ca3af;
  margin: 0 4px;
}

.preview-box {
  margin-top: 8px;
}

.diff-line {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
  font-size: 12px;
}

.diff-before {
  color: #9ca3af;
  text-decoration: line-through;
}

.diff-after {
  color: #059669;
}

.import-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.import-tip {
  margin: 0;
  font-size: 13px;
  color: #4b5563;
}

.file-picker {
  padding: 12px;
  border: 1px dashed #cbd5e1;
  border-radius: 6px;
}

.error-list {
  margin: 8px 0 0;
  padding-left: 18px;
  max-height: 160px;
  overflow-y: auto;
  font-size: 12px;
  color: #dc2626;
}
</style>
