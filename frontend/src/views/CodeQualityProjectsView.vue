<template>
  <div class="cq-page">
    <div class="summary-bar">
      <div class="stat-chip" @click="quickFilterStatus('')">
        <span class="stat-label">当前命中工程</span>
        <span class="stat-value">{{ summary.total_count }}</span>
      </div>
      <div
        class="stat-chip stat-danger"
        :class="{ active: query.rule_set_status === 'missing' }"
        @click="quickFilterStatus('missing')"
      >
        <span class="stat-label">无效规则集</span>
        <span class="stat-value">{{ summary.missing_rule_set_count }}</span>
      </div>
      <div
        class="stat-chip stat-warn"
        :class="{ active: query.rule_set_status === 'unbound' }"
        @click="quickFilterStatus('unbound')"
      >
        <span class="stat-label">未绑定规则集</span>
        <span class="stat-value">{{ summary.unbound_count }}</span>
      </div>
      <div class="summary-spacer" />
      <el-button size="small" @click="openCloneDialog">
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
      <el-button size="small" @click="openGroupDrawer">
        <el-icon><FolderOpened /></el-icon>
        <span>组件分组</span>
      </el-button>
      <el-button type="primary" size="small" @click="openCreateProject">
        <el-icon><Plus /></el-icon>
        <span>新建工程</span>
      </el-button>
    </div>

    <el-card shadow="never" class="main-card">
      <div class="filter-row">
        <el-select
          v-model="query.search_version"
          placeholder="版本"
          clearable
          filterable
          style="width: 110px"
          @change="handleVersionChange"
        >
          <el-option v-for="v in filterOptions.search_versions" :key="v" :label="v" :value="v" />
        </el-select>
        <el-select
          v-model="query.group_name"
          placeholder="组件名"
          clearable
          filterable
          style="width: 150px"
          @change="handleSearch"
        >
          <el-option v-for="g in filterOptions.group_names" :key="g" :label="g" :value="g" />
        </el-select>
        <el-select
          v-model="query.c_version"
          placeholder="C版本号"
          clearable
          filterable
          style="width: 170px"
          @change="handleSearch"
        >
          <el-option v-for="cv in filterOptions.c_versions" :key="cv" :label="cv" :value="cv" />
        </el-select>
        <el-select
          v-model="query.whitebox_rule_set_id"
          placeholder="基线规则集"
          clearable
          filterable
          style="width: 170px"
          @change="handleSearch"
        >
          <el-option
            v-for="rs in filterOptions.whitebox_rule_set_ids"
            :key="rs"
            :label="rs"
            :value="rs"
          />
        </el-select>
        <el-select
          v-model="query.rule_set_status"
          placeholder="规则集校验"
          clearable
          style="width: 130px"
          @change="handleSearch"
        >
          <el-option label="有效规则集" value="valid" />
          <el-option label="规则集缺失" value="missing" />
          <el-option label="未绑定" value="unbound" />
        </el-select>
        <el-input
          v-model="query.search"
          placeholder="搜索工程名 / 真实工程名 / 子模块 / 工具..."
          clearable
          style="width: 240px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-button type="primary" plain @click="handleSearch">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
        <el-button link type="primary" @click="showAdvancedFilters = !showAdvancedFilters">
          {{ showAdvancedFilters ? '收起高级筛选' : '高级筛选' }}
        </el-button>
      </div>

      <div v-if="showAdvancedFilters" class="filter-row advanced-row">
        <el-select
          v-model="query.data_type"
          placeholder="工程级别"
          clearable
          style="width: 130px"
          @change="handleSearch"
        >
          <el-option label="版本级" value="版本级" />
          <el-option label="全量源码级" value="全量源码级" />
        </el-select>
        <el-select
          v-model="query.lan"
          placeholder="语言"
          clearable
          filterable
          style="width: 120px"
          @change="handleSearch"
        >
          <el-option v-for="l in filterOptions.lans" :key="l" :label="l" :value="l" />
        </el-select>
        <el-select
          v-model="query.source_type"
          placeholder="代码类型"
          clearable
          filterable
          style="width: 130px"
          @change="handleSearch"
        >
          <el-option v-for="s in filterOptions.source_types" :key="s" :label="s" :value="s" />
        </el-select>
        <el-select
          v-model="query.code_level"
          placeholder="代码级别"
          clearable
          style="width: 110px"
          @change="handleSearch"
        >
          <el-option label="Level 1" value="1" />
          <el-option label="Level 2" value="2" />
        </el-select>
        <el-input
          v-model="query.sub_group"
          placeholder="包含子模块（如 CRM）"
          clearable
          style="width: 180px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
        <el-input
          v-model="query.support_tools"
          placeholder="包含工具（如 clang-tidy）"
          clearable
          style="width: 190px"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        />
      </div>

      <div class="batch-bar">
        <div class="batch-info">
          <span>
            已勾选 <strong>{{ selectedIds.length }}</strong> 条（支持跨页）
          </span>
          <el-divider direction="vertical" />
          <span>
            当前筛选共命中 <strong>{{ total }}</strong> 条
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
            批量修改配置 / 规则集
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
        v-loading="loading"
        :data="projects"
        stripe
        border
        size="small"
        style="width: 100%"
        @select="handleSelectRow"
        @select-all="handleSelectAll"
      >
        <el-table-column type="selection" width="44" />
        <el-table-column prop="search_version" label="版本" width="76" fixed="left">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ row.search_version }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="project_name"
          label="工程名 / 真实工程名"
          min-width="210"
          fixed="left"
        >
          <template #default="{ row }">
            <div class="cell-primary">{{ row.project_name }}</div>
            <div v-if="row.project_real_name" class="cell-sub">{{ row.project_real_name }}</div>
          </template>
        </el-table-column>
        <el-table-column label="组件 / C版本" min-width="170">
          <template #default="{ row }">
            <div class="cell-primary">
              {{ row.group_name }}
              <span v-if="row.group_id !== null" class="muted-id">#{{ row.group_id }}</span>
            </div>
            <div class="cell-sub">{{ row.c_version || '-' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="基线规则集" min-width="180">
          <template #default="{ row }">
            <template v-if="row.whitebox_rule_set_id">
              <el-button
                v-if="row.rule_set_valid"
                link
                type="primary"
                size="small"
                @click="jumpToRuleSet(row)"
              >
                {{ row.whitebox_rule_set_id }}
                <span class="rule-count-badge">({{ row.rule_set_rule_count }})</span>
              </el-button>
              <el-tooltip v-else content="该版本基线规则表中未找到此规则集" placement="top">
                <el-tag type="danger" size="small" effect="light">
                  {{ row.whitebox_rule_set_id }}（缺失）
                </el-tag>
              </el-tooltip>
            </template>
            <el-tag v-else type="info" size="small" effect="plain">未绑定</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="级别 / 语言 / 类型" min-width="165">
          <template #default="{ row }">
            <div class="tag-group">
              <el-tag
                size="small"
                :type="row.data_type === '全量源码级' ? 'warning' : 'info'"
                effect="plain"
              >
                {{ row.data_type }}
              </el-tag>
              <el-tag size="small" :type="row.code_level === 1 ? 'success' : 'info'" effect="plain">
                L{{ row.code_level }}
              </el-tag>
              <el-tag v-if="row.lan" size="small" effect="plain">{{ row.lan }}</el-tag>
              <el-tag v-if="row.source_type" size="small" type="info" effect="plain">
                {{ row.source_type }}
              </el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="Domain" min-width="120">
          <template #default="{ row }">
            <div class="cell-primary">{{ row.domain || '-' }}</div>
            <div v-if="row.domain_id" class="cell-sub">ID: {{ row.domain_id }}</div>
          </template>
        </el-table-column>
        <el-table-column label="子模块 (sub_group)" min-width="150">
          <template #default="{ row }">
            <div class="tag-group">
              <el-tag
                v-for="item in splitTokens(row.sub_group)"
                :key="item"
                size="small"
                effect="plain"
              >
                {{ item }}
              </el-tag>
              <span v-if="!row.sub_group" class="muted-id">-</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="支持工具 (support_tools)" min-width="200">
          <template #default="{ row }">
            <div class="tag-group">
              <el-tag
                v-for="tool in splitTokens(row.support_tools)"
                :key="tool"
                size="small"
                type="info"
                effect="plain"
              >
                {{ tool }}
              </el-tag>
              <span v-if="!row.support_tools" class="muted-id">-</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEditProject(row)">
              编辑
            </el-button>
            <el-button link type="success" size="small" @click="openCopyProject(row)">
              复制
            </el-button>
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
          :page-sizes="[20, 50, 100, 200]"
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="fetchProjects"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="projectDialogVisible"
      :title="editingProjectId ? '编辑工程配置' : '新建工程配置'"
      width="720px"
    >
      <el-form
        ref="projectFormRef"
        :model="projectForm"
        :rules="projectFormRules"
        label-width="120px"
      >
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="版本" prop="search_version">
              <el-select
                v-model="projectForm.search_version"
                filterable
                allow-create
                default-first-option
                placeholder="如 27B"
                style="width: 100%"
              >
                <el-option
                  v-for="v in filterOptions.search_versions"
                  :key="v"
                  :label="v"
                  :value="v"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="组件分组" prop="group_name">
              <el-select
                v-model="projectForm.group_name"
                filterable
                allow-create
                default-first-option
                placeholder="选择或输入组件名"
                style="width: 100%"
                @change="handleFormGroupChange"
              >
                <el-option
                  v-for="g in summaryGroups"
                  :key="g.id"
                  :label="`${g.group_name} (#${g.id})`"
                  :value="g.group_name"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="组件 ID">
              <el-input-number
                v-model="projectForm.group_id"
                :min="1"
                controls-position="right"
                placeholder="自动关联"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="C版本号" prop="c_version">
              <el-input v-model="projectForm.c_version" placeholder="如 HERT BBU 52C10" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="工程名" prop="project_name">
              <el-input v-model="projectForm.project_name" placeholder="如 hert_5g" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="真实工程名">
              <el-input
                v-model="projectForm.project_real_name"
                placeholder="如 211231234_hert_5g"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Domain">
              <el-input v-model="projectForm.domain" placeholder="Default" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Domain ID">
              <el-input v-model="projectForm.domain_id" placeholder="外部接口获取的 domain_id" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="工程级别" prop="data_type">
              <el-select v-model="projectForm.data_type" style="width: 100%">
                <el-option label="版本级" value="版本级" />
                <el-option label="全量源码级" value="全量源码级" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="代码级别" prop="code_level">
              <el-radio-group v-model="projectForm.code_level">
                <el-radio :value="1">Level 1</el-radio>
                <el-radio :value="2">Level 2</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="语言 (lan)">
              <el-select
                v-model="projectForm.lan"
                filterable
                allow-create
                default-first-option
                clearable
                placeholder="clike / python / lua"
                style="width: 100%"
              >
                <el-option v-for="l in lanPresetOptions" :key="l" :label="l" :value="l" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="代码类型">
              <el-select
                v-model="projectForm.source_type"
                filterable
                allow-create
                default-first-option
                clearable
                placeholder="self_dev / adapt..."
                style="width: 100%"
              >
                <el-option v-for="s in sourceTypePresetOptions" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="基线规则集">
              <el-select
                v-model="projectForm.whitebox_rule_set_id"
                filterable
                allow-create
                default-first-option
                clearable
                placeholder="选择或输入规则集名称（如 27B_HERT）"
                style="width: 100%"
              >
                <el-option
                  v-for="rs in filterOptions.defined_rule_set_ids"
                  :key="rs"
                  :label="rs"
                  :value="rs"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="子模块">
              <el-select
                v-model="projectForm.sub_group_list"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="选择或输入后回车添加，保存时自动用逗号分隔"
                style="width: 100%"
              >
                <el-option
                  v-for="sg in filterOptions.sub_groups"
                  :key="sg"
                  :label="sg"
                  :value="sg"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="支持工具">
              <el-select
                v-model="projectForm.support_tools_list"
                multiple
                filterable
                allow-create
                default-first-option
                placeholder="选择或输入后回车添加，保存时自动用逗号分隔"
                style="width: 100%"
              >
                <el-option v-for="t in toolPresetOptions" :key="t" :label="t" :value="t" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="projectDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitProject">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchUpdateVisible" title="批量修改工程配置" width="660px">
      <el-form label-width="130px">
        <el-form-item label="作用范围">
          <el-radio-group v-model="batchUpdateForm.scope">
            <el-radio value="ids" :disabled="selectedIds.length === 0">
              已勾选行（{{ selectedIds.length }} 条）
            </el-radio>
            <el-radio value="filter">当前筛选全部命中行（{{ total }} 条）</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-divider content-position="left">选择要批量修改的字段（勾选后生效）</el-divider>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_rule_set">基线规则集</el-checkbox>
          </template>
          <el-select
            v-model="batchUpdateForm.whitebox_rule_set_id"
            :disabled="!batchUpdateForm.enable_rule_set"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="选择或输入目标规则集（留空即解绑）"
            style="width: 100%"
          >
            <el-option
              v-for="rs in filterOptions.defined_rule_set_ids"
              :key="rs"
              :label="rs"
              :value="rs"
            />
          </el-select>
        </el-form-item>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_code_level">代码级别</el-checkbox>
          </template>
          <el-radio-group
            v-model="batchUpdateForm.code_level"
            :disabled="!batchUpdateForm.enable_code_level"
          >
            <el-radio :value="1">Level 1</el-radio>
            <el-radio :value="2">Level 2</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_data_type">工程级别</el-checkbox>
          </template>
          <el-select
            v-model="batchUpdateForm.data_type"
            :disabled="!batchUpdateForm.enable_data_type"
            style="width: 220px"
          >
            <el-option label="版本级" value="版本级" />
            <el-option label="全量源码级" value="全量源码级" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_lan">语言 (lan)</el-checkbox>
          </template>
          <el-select
            v-model="batchUpdateForm.lan"
            :disabled="!batchUpdateForm.enable_lan"
            filterable
            allow-create
            default-first-option
            style="width: 220px"
          >
            <el-option v-for="l in lanPresetOptions" :key="l" :label="l" :value="l" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_source_type">代码类型</el-checkbox>
          </template>
          <el-select
            v-model="batchUpdateForm.source_type"
            :disabled="!batchUpdateForm.enable_source_type"
            filterable
            allow-create
            default-first-option
            style="width: 220px"
          >
            <el-option v-for="s in sourceTypePresetOptions" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_sub_group">子模块</el-checkbox>
          </template>
          <div class="inline-token-edit">
            <el-select
              v-model="batchUpdateForm.sub_group_mode"
              :disabled="!batchUpdateForm.enable_sub_group"
              style="width: 100px"
            >
              <el-option label="覆盖" value="replace" />
              <el-option label="追加" value="add" />
              <el-option label="移除" value="remove" />
            </el-select>
            <el-select
              v-model="batchUpdateForm.sub_group_list"
              :disabled="!batchUpdateForm.enable_sub_group"
              multiple
              filterable
              allow-create
              default-first-option
              placeholder="选择或输入子模块"
              style="flex: 1"
            >
              <el-option v-for="sg in filterOptions.sub_groups" :key="sg" :label="sg" :value="sg" />
            </el-select>
          </div>
        </el-form-item>

        <el-form-item>
          <template #label>
            <el-checkbox v-model="batchUpdateForm.enable_support_tools">支持工具</el-checkbox>
          </template>
          <div class="inline-token-edit">
            <el-select
              v-model="batchUpdateForm.support_tools_mode"
              :disabled="!batchUpdateForm.enable_support_tools"
              style="width: 100px"
            >
              <el-option label="覆盖" value="replace" />
              <el-option label="追加" value="add" />
              <el-option label="移除" value="remove" />
            </el-select>
            <el-select
              v-model="batchUpdateForm.support_tools_list"
              :disabled="!batchUpdateForm.enable_support_tools"
              multiple
              filterable
              allow-create
              default-first-option
              placeholder="选择或输入工具"
              style="flex: 1"
            >
              <el-option v-for="t in toolPresetOptions" :key="t" :label="t" :value="t" />
            </el-select>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="batchUpdateVisible = false">取消</el-button>
        <el-button type="primary" :loading="batchSubmitting" @click="submitBatchUpdate">
          确认批量修改
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchReplaceVisible" title="批量子字符串查找替换" width="820px">
      <el-form label-width="96px">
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
              <el-select v-model="rule.field" style="width: 170px" @change="replacePreview = null">
                <el-option
                  v-for="f in replaceableFieldOptions"
                  :key="f.value"
                  :label="f.label"
                  :value="f.value"
                />
              </el-select>
              <el-input
                v-model="rule.find"
                placeholder="查找子串（如 51C10）"
                style="flex: 1"
                @input="replacePreview = null"
              />
              <span class="arrow-sep">→</span>
              <el-input
                v-model="rule.replace"
                placeholder="替换为（如 52C00，留空即删除）"
                style="flex: 1"
                @input="replacePreview = null"
              />
              <el-button
                link
                type="danger"
                :disabled="batchReplaceForm.replacements.length <= 1"
                @click="removeReplaceRule(idx)"
              >
                删除
              </el-button>
            </div>
            <el-button size="small" plain @click="addReplaceRule">+ 添加替换规则</el-button>
          </div>
        </el-form-item>
      </el-form>

      <div v-if="replacePreview" class="preview-box">
        <el-alert
          :title="`范围内共 ${replacePreview.matched_count} 条，预计修改 ${replacePreview.changed_count} 条（下方展示前 ${replacePreview.previews.length} 条变更样例）`"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 10px"
        />
        <el-table :data="replacePreview.previews" size="small" border max-height="240">
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column prop="label" label="工程名" width="170" show-overflow-tooltip />
          <el-table-column label="字段变更对比">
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
          确认执行替换
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="cloneDialogVisible" title="跨版本克隆工程配置" width="840px">
      <el-form label-width="110px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="源版本" required>
              <el-select
                v-model="cloneForm.source_search_version"
                filterable
                style="width: 100%"
                @change="clonePreview = null"
              >
                <el-option
                  v-for="v in filterOptions.search_versions"
                  :key="v"
                  :label="v"
                  :value="v"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="目标版本" required>
              <el-input
                v-model="cloneForm.target_search_version"
                placeholder="如 28B"
                @input="clonePreview = null"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="限定组件">
              <el-select
                v-model="cloneForm.group_name"
                clearable
                filterable
                placeholder="留空则克隆源版本全部组件"
                style="width: 100%"
                @change="clonePreview = null"
              >
                <el-option v-for="g in filterOptions.group_names" :key="g" :label="g" :value="g" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="限定 C版本">
              <el-input
                v-model="cloneForm.c_version"
                clearable
                placeholder="留空则不限"
                @input="clonePreview = null"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="克隆时替换">
          <div class="replace-rule-list">
            <div v-for="(rule, idx) in cloneForm.replacements" :key="idx" class="replace-rule-row">
              <el-select v-model="rule.field" style="width: 170px" @change="clonePreview = null">
                <el-option
                  v-for="f in cloneReplaceableFieldOptions"
                  :key="f.value"
                  :label="f.label"
                  :value="f.value"
                />
              </el-select>
              <el-input
                v-model="rule.find"
                placeholder="查找子串"
                style="flex: 1"
                @input="clonePreview = null"
              />
              <span class="arrow-sep">→</span>
              <el-input
                v-model="rule.replace"
                placeholder="替换为"
                style="flex: 1"
                @input="clonePreview = null"
              />
              <el-button link type="danger" @click="cloneForm.replacements.splice(idx, 1)">
                删除
              </el-button>
            </div>
            <div class="clone-rule-btns">
              <el-button size="small" plain @click="addCloneReplaceRule">+ 添加替换规则</el-button>
              <el-button size="small" type="primary" link @click="fillRuleSetPrefixReplacement">
                自动填入规则集版本前缀替换
              </el-button>
            </div>
          </div>
        </el-form-item>
      </el-form>

      <div v-if="clonePreview" class="preview-box">
        <el-alert
          :title="`将从 ${cloneForm.source_search_version} 克隆 ${clonePreview.source_count} 条工程配置到 ${cloneForm.target_search_version}（下方展示前 ${clonePreview.previews.length} 条样例）`"
          type="success"
          :closable="false"
          show-icon
          style="margin-bottom: 10px"
        />
        <el-table :data="clonePreview.previews" size="small" border max-height="240">
          <el-table-column label="工程名 (前 → 后)" min-width="200">
            <template #default="{ row }">
              <span>{{ row.before.project_name }}</span>
              <span class="arrow-sep">→</span>
              <strong class="diff-after">{{ row.after.project_name }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="C版本 (前 → 后)" min-width="200">
            <template #default="{ row }">
              <span>{{ row.before.c_version }}</span>
              <span class="arrow-sep">→</span>
              <strong class="diff-after">{{ row.after.c_version }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="规则集 (前 → 后)" min-width="180">
            <template #default="{ row }">
              <span>{{ row.before.whitebox_rule_set_id || '-' }}</span>
              <span class="arrow-sep">→</span>
              <strong class="diff-after">{{ row.after.whitebox_rule_set_id || '-' }}</strong>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <template #footer>
        <el-button @click="cloneDialogVisible = false">取消</el-button>
        <el-button :loading="cloneLoading" @click="runCloneVersion(true)">预览克隆</el-button>
        <el-button type="primary" :loading="cloneLoading" @click="runCloneVersion(false)">
          确认克隆
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchDeleteVisible" title="批量删除工程配置" width="520px">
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
      <el-alert
        title="删除后不可恢复，建议先导出 CSV 备份。"
        type="warning"
        show-icon
        :closable="false"
      />
      <template #footer>
        <el-button @click="batchDeleteVisible = false">取消</el-button>
        <el-button type="danger" :loading="batchSubmitting" @click="submitBatchDelete">
          确认删除
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importDialogVisible" title="CSV 批量导入工程配置" width="560px">
      <div class="import-body">
        <p class="import-tip">
          请按模板列头准备 UTF-8 编码的 CSV 文件。<code>group_id</code> 留空时将按
          <code>group_name</code> 自动匹配 <code>tbl_summary_group</code>。
        </p>
        <el-button
          size="small"
          link
          type="primary"
          @click="codeQualityApi.projects.downloadTemplate()"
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
        <div v-if="importResult" class="import-result">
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

    <el-drawer
      v-model="groupDrawerVisible"
      title="组件汇总分组管理 (tbl_summary_group)"
      size="460px"
    >
      <div class="drawer-toolbar">
        <el-input
          v-model="newGroupName"
          placeholder="输入新组件名（如 HERT BBU）"
          clearable
          @keyup.enter="handleCreateGroup"
        />
        <el-button type="primary" :loading="groupSubmitting" @click="handleCreateGroup">
          新增
        </el-button>
      </div>
      <el-table :data="summaryGroups" size="small" border stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="group_name" label="组件名" />
        <el-table-column prop="project_count" label="工程数" width="80" align="center" />
        <el-table-column label="操作" width="76">
          <template #default="{ row }">
            <el-popconfirm title="确认删除该组件分组吗？" @confirm="handleDeleteGroup(row.id)">
              <template #reference>
                <el-button link type="danger" size="small">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { codeQualityApi } from '@/api/codeQuality'

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const exporting = ref(false)
const submitting = ref(false)
const batchSubmitting = ref(false)
const showAdvancedFilters = ref(false)

const projects = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const tableRef = ref(null)
const selectedMap = reactive(new Map())
const selectedIds = computed(() => Array.from(selectedMap.keys()))

const summaryGroups = ref([])
const filterOptions = reactive({
  search_versions: [],
  group_names: [],
  c_versions: [],
  source_types: [],
  lans: [],
  whitebox_rule_set_ids: [],
  defined_rule_set_ids: [],
  sub_groups: [],
  support_tools: [],
})
const summary = reactive({
  total_count: 0,
  unbound_count: 0,
  missing_rule_set_count: 0,
})

const query = reactive({
  search_version: '',
  group_name: '',
  c_version: '',
  whitebox_rule_set_id: '',
  rule_set_status: '',
  search: '',
  data_type: '',
  lan: '',
  source_type: '',
  code_level: '',
  sub_group: '',
  support_tools: '',
})

const lanPresetOptions = computed(() =>
  Array.from(new Set(['clike', 'python', 'lua', ...filterOptions.lans])),
)
const sourceTypePresetOptions = computed(() =>
  Array.from(
    new Set([
      'self_dev',
      'self_tool',
      'adapt',
      'risk_mbts',
      'bsdiy',
      ...filterOptions.source_types,
    ]),
  ),
)
const toolPresetOptions = computed(() =>
  Array.from(
    new Set([
      'codestyle',
      'codemars',
      'clang-tidy',
      'secbrella',
      'cmetrics',
      'secoptions',
      'cooddy',
      'codex-soter',
      ...filterOptions.support_tools,
    ]),
  ),
)

const replaceableFieldOptions = [
  { label: '版本 (search_version)', value: 'search_version' },
  { label: 'C版本号 (c_version)', value: 'c_version' },
  { label: '工程名 (project_name)', value: 'project_name' },
  { label: '真实工程名 (project_real_name)', value: 'project_real_name' },
  { label: '基线规则集 (whitebox_rule_set_id)', value: 'whitebox_rule_set_id' },
  { label: '组件名 (group_name)', value: 'group_name' },
  { label: 'Domain (domain)', value: 'domain' },
  { label: '子模块 (sub_group)', value: 'sub_group' },
  { label: '支持工具 (support_tools)', value: 'support_tools' },
]

const cloneReplaceableFieldOptions = replaceableFieldOptions.filter(
  (item) => item.value !== 'search_version',
)

function splitTokens(val) {
  if (!val) return []
  return String(val)
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

function buildFilterParams() {
  const params = {}
  Object.entries(query).forEach(([key, val]) => {
    if (val !== '' && val !== null && val !== undefined) {
      params[key] = val
    }
  })
  return params
}

async function fetchSummaryGroups() {
  summaryGroups.value = await codeQualityApi.summaryGroups.listAll()
}

async function fetchFilterOptions() {
  const data = await codeQualityApi.projects.filterOptions(buildFilterParams())
  filterOptions.search_versions = data.search_versions || []
  filterOptions.group_names = data.group_names || []
  filterOptions.c_versions = data.c_versions || []
  filterOptions.source_types = data.source_types || []
  filterOptions.lans = data.lans || []
  filterOptions.whitebox_rule_set_ids = data.whitebox_rule_set_ids || []
  filterOptions.defined_rule_set_ids = data.defined_rule_set_ids || []
  filterOptions.sub_groups = data.sub_groups || []
  filterOptions.support_tools = data.support_tools || []
  Object.assign(
    summary,
    data.summary || { total_count: 0, unbound_count: 0, missing_rule_set_count: 0 },
  )
}

async function fetchProjects() {
  loading.value = true
  try {
    const data = await codeQualityApi.projects.list({
      ...buildFilterParams(),
      page: page.value,
      page_size: pageSize.value,
    })
    projects.value = data.results || []
    total.value = data.count || 0
    await nextTick()
    restoreSelection()
  } finally {
    loading.value = false
  }
}

function restoreSelection() {
  if (!tableRef.value) return
  projects.value.forEach((row) => {
    tableRef.value.toggleRowSelection(row, selectedMap.has(row.id))
  })
}

function handleSelectRow(selection, row) {
  const exists = selection.some((item) => item.id === row.id)
  if (exists) {
    selectedMap.set(row.id, row)
  } else {
    selectedMap.delete(row.id)
  }
}

function handleSelectAll(selection) {
  if (selection.length > 0) {
    projects.value.forEach((row) => selectedMap.set(row.id, row))
  } else {
    projects.value.forEach((row) => selectedMap.delete(row.id))
  }
}

function clearSelection() {
  selectedMap.clear()
  tableRef.value?.clearSelection()
}

async function refreshAll() {
  await Promise.all([fetchFilterOptions(), fetchProjects()])
}

function handleSearch() {
  page.value = 1
  refreshAll()
}

function handleVersionChange() {
  query.c_version = ''
  query.whitebox_rule_set_id = ''
  handleSearch()
}

function quickFilterStatus(statusVal) {
  query.rule_set_status = query.rule_set_status === statusVal ? '' : statusVal
  handleSearch()
}

function resetFilters() {
  Object.keys(query).forEach((k) => {
    query[k] = ''
  })
  page.value = 1
  refreshAll()
}

function handleSizeChange() {
  page.value = 1
  fetchProjects()
}

function jumpToRuleSet(row) {
  router.push({
    path: '/code-quality/rules',
    query: {
      search_version: row.search_version,
      whitebox_rule_set_id: row.whitebox_rule_set_id,
    },
  })
}

const projectDialogVisible = ref(false)
const editingProjectId = ref(null)
const projectFormRef = ref(null)
const projectForm = reactive({
  search_version: '',
  group_name: '',
  group_id: null,
  c_version: '',
  domain: 'Default',
  domain_id: '',
  data_type: '版本级',
  project_name: '',
  project_real_name: '',
  source_type: '',
  lan: '',
  sub_group_list: [],
  code_level: 1,
  whitebox_rule_set_id: '',
  support_tools_list: [],
})

const projectFormRules = {
  search_version: [{ required: true, message: '请输入版本号', trigger: 'change' }],
  group_name: [{ required: true, message: '请选择或输入组件名', trigger: 'change' }],
  c_version: [{ required: true, message: '请输入 C 版本号', trigger: 'blur' }],
  project_name: [{ required: true, message: '请输入工程名', trigger: 'blur' }],
}

function fillProjectForm(row = null) {
  projectForm.search_version = row?.search_version || query.search_version || ''
  projectForm.group_name = row?.group_name || ''
  projectForm.group_id = row?.group_id ?? null
  projectForm.c_version = row?.c_version || ''
  projectForm.domain = row?.domain || 'Default'
  projectForm.domain_id = row?.domain_id || ''
  projectForm.data_type = row?.data_type || '版本级'
  projectForm.project_name = row?.project_name || ''
  projectForm.project_real_name = row?.project_real_name || ''
  projectForm.source_type = row?.source_type || ''
  projectForm.lan = row?.lan || ''
  projectForm.sub_group_list = splitTokens(row?.sub_group)
  projectForm.code_level = row?.code_level || 1
  projectForm.whitebox_rule_set_id = row?.whitebox_rule_set_id || ''
  projectForm.support_tools_list = splitTokens(row?.support_tools)
}

function openCreateProject() {
  editingProjectId.value = null
  fillProjectForm(null)
  projectDialogVisible.value = true
}

function openEditProject(row) {
  editingProjectId.value = row.id
  fillProjectForm(row)
  projectDialogVisible.value = true
}

function openCopyProject(row) {
  editingProjectId.value = null
  fillProjectForm({ ...row, project_name: `${row.project_name}_copy` })
  projectDialogVisible.value = true
}

function handleFormGroupChange(name) {
  const matched = summaryGroups.value.find((g) => g.group_name === name)
  projectForm.group_id = matched ? matched.id : null
}

async function submitProject() {
  await projectFormRef.value.validate()
  submitting.value = true
  try {
    const payload = {
      search_version: projectForm.search_version,
      group_name: projectForm.group_name,
      group_id: projectForm.group_id,
      c_version: projectForm.c_version,
      domain: projectForm.domain || 'Default',
      domain_id: projectForm.domain_id,
      data_type: projectForm.data_type,
      project_name: projectForm.project_name,
      project_real_name: projectForm.project_real_name,
      source_type: projectForm.source_type,
      lan: projectForm.lan,
      sub_group: projectForm.sub_group_list.join(','),
      code_level: projectForm.code_level,
      whitebox_rule_set_id: projectForm.whitebox_rule_set_id || '',
      support_tools: projectForm.support_tools_list.join(','),
    }
    if (editingProjectId.value) {
      await codeQualityApi.projects.update(editingProjectId.value, payload)
      ElMessage.success('工程配置已更新')
    } else {
      await codeQualityApi.projects.create(payload)
      ElMessage.success('工程配置已创建')
    }
    projectDialogVisible.value = false
    await refreshAll()
  } finally {
    submitting.value = false
  }
}

async function handleDeleteProject(id) {
  await codeQualityApi.projects.remove(id)
  selectedMap.delete(id)
  ElMessage.success('已删除')
  await refreshAll()
}

const batchUpdateVisible = ref(false)
const batchUpdateForm = reactive({
  scope: 'ids',
  enable_rule_set: true,
  whitebox_rule_set_id: '',
  enable_code_level: false,
  code_level: 1,
  enable_data_type: false,
  data_type: '版本级',
  enable_lan: false,
  lan: '',
  enable_source_type: false,
  source_type: '',
  enable_sub_group: false,
  sub_group_mode: 'add',
  sub_group_list: [],
  enable_support_tools: false,
  support_tools_mode: 'add',
  support_tools_list: [],
})

function openBatchUpdateDialog() {
  batchUpdateForm.scope = selectedIds.value.length > 0 ? 'ids' : 'filter'
  batchUpdateForm.enable_rule_set = true
  batchUpdateForm.whitebox_rule_set_id = ''
  batchUpdateForm.enable_code_level = false
  batchUpdateForm.enable_data_type = false
  batchUpdateForm.enable_lan = false
  batchUpdateForm.enable_source_type = false
  batchUpdateForm.enable_sub_group = false
  batchUpdateForm.sub_group_list = []
  batchUpdateForm.enable_support_tools = false
  batchUpdateForm.support_tools_list = []
  batchUpdateVisible.value = true
}

async function submitBatchUpdate() {
  const payload = {
    scope: batchUpdateForm.scope,
    ids: batchUpdateForm.scope === 'ids' ? selectedIds.value : [],
    filters: batchUpdateForm.scope === 'filter' ? buildFilterParams() : {},
    dry_run: false,
  }
  let hasField = false
  if (batchUpdateForm.enable_rule_set) {
    payload.whitebox_rule_set_id = batchUpdateForm.whitebox_rule_set_id || ''
    hasField = true
  }
  if (batchUpdateForm.enable_code_level) {
    payload.code_level = batchUpdateForm.code_level
    hasField = true
  }
  if (batchUpdateForm.enable_data_type) {
    payload.data_type = batchUpdateForm.data_type
    hasField = true
  }
  if (batchUpdateForm.enable_lan) {
    payload.lan = batchUpdateForm.lan
    hasField = true
  }
  if (batchUpdateForm.enable_source_type) {
    payload.source_type = batchUpdateForm.source_type
    hasField = true
  }
  if (batchUpdateForm.enable_sub_group) {
    payload.sub_group = batchUpdateForm.sub_group_list.join(',')
    payload.sub_group_mode = batchUpdateForm.sub_group_mode
    hasField = true
  }
  if (batchUpdateForm.enable_support_tools) {
    payload.support_tools = batchUpdateForm.support_tools_list.join(',')
    payload.support_tools_mode = batchUpdateForm.support_tools_mode
    hasField = true
  }
  if (!hasField) {
    ElMessage.warning('请至少勾选一个待修改字段')
    return
  }

  batchSubmitting.value = true
  try {
    const preview = await codeQualityApi.projects.batchUpdate({ ...payload, dry_run: true })
    if (preview.matched_count === 0) {
      ElMessage.warning('未命中任何工程记录')
      return
    }
    await ElMessageBox.confirm(
      `本次操作将批量更新 ${preview.matched_count} 条工程配置，确认继续吗？`,
      '批量修改确认',
      { type: 'warning' },
    )
    const res = await codeQualityApi.projects.batchUpdate(payload)
    ElMessage.success(`已成功批量更新 ${res.updated_count} 条工程配置`)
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
  replacements: [{ field: 'c_version', find: '', replace: '' }],
})

function openBatchReplaceDialog() {
  batchReplaceForm.scope = selectedIds.value.length > 0 ? 'ids' : 'filter'
  batchReplaceForm.replacements = [
    { field: 'c_version', find: '', replace: '' },
    { field: 'project_name', find: '', replace: '' },
  ]
  replacePreview.value = null
  batchReplaceVisible.value = true
}

function addReplaceRule() {
  batchReplaceForm.replacements.push({ field: 'whitebox_rule_set_id', find: '', replace: '' })
  replacePreview.value = null
}

function removeReplaceRule(idx) {
  batchReplaceForm.replacements.splice(idx, 1)
  replacePreview.value = null
}

async function runBatchReplace(dryRun) {
  const validRules = batchReplaceForm.replacements.filter((r) => r.field && r.find)
  if (!validRules.length) {
    ElMessage.warning('请至少填写一条有效的查找内容')
    return
  }
  replaceLoading.value = true
  try {
    const payload = {
      scope: batchReplaceForm.scope,
      ids: batchReplaceForm.scope === 'ids' ? selectedIds.value : [],
      filters: batchReplaceForm.scope === 'filter' ? buildFilterParams() : {},
      replacements: validRules,
      dry_run: dryRun,
    }
    if (!dryRun) {
      const pre = await codeQualityApi.projects.batchReplace({ ...payload, dry_run: true })
      replacePreview.value = pre
      if (pre.changed_count === 0) {
        ElMessage.info('没有需要修改的记录')
        return
      }
      await ElMessageBox.confirm(
        `共命中 ${pre.matched_count} 条记录，其中 ${pre.changed_count} 条将被修改，确认执行替换？`,
        '确认批量查找替换',
        { type: 'warning' },
      )
      const res = await codeQualityApi.projects.batchReplace(payload)
      ElMessage.success(`已替换 ${res.updated_count} 条工程配置`)
      batchReplaceVisible.value = false
      clearSelection()
      await refreshAll()
    } else {
      replacePreview.value = await codeQualityApi.projects.batchReplace(payload)
    }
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
  group_name: '',
  c_version: '',
  replacements: [],
})

function openCloneDialog() {
  cloneForm.source_search_version = query.search_version || filterOptions.search_versions[0] || ''
  cloneForm.target_search_version = ''
  cloneForm.group_name = query.group_name || ''
  cloneForm.c_version = ''
  cloneForm.replacements = [
    { field: 'c_version', find: '', replace: '' },
    { field: 'project_name', find: '', replace: '' },
    { field: 'whitebox_rule_set_id', find: '', replace: '' },
  ]
  clonePreview.value = null
  cloneDialogVisible.value = true
}

function addCloneReplaceRule() {
  cloneForm.replacements.push({ field: 'project_real_name', find: '', replace: '' })
  clonePreview.value = null
}

function fillRuleSetPrefixReplacement() {
  if (!cloneForm.source_search_version || !cloneForm.target_search_version) {
    ElMessage.warning('请先填写源版本与目标版本')
    return
  }
  const existing = cloneForm.replacements.find((r) => r.field === 'whitebox_rule_set_id')
  const findVal = `${cloneForm.source_search_version}_`
  const replaceVal = `${cloneForm.target_search_version}_`
  if (existing) {
    existing.find = findVal
    existing.replace = replaceVal
  } else {
    cloneForm.replacements.push({
      field: 'whitebox_rule_set_id',
      find: findVal,
      replace: replaceVal,
    })
  }
  clonePreview.value = null
}

async function runCloneVersion(dryRun) {
  if (!cloneForm.source_search_version || !cloneForm.target_search_version.trim()) {
    ElMessage.warning('请填写源版本和目标版本')
    return
  }
  cloneLoading.value = true
  try {
    const filters = {}
    if (cloneForm.group_name) filters.group_name = cloneForm.group_name
    if (cloneForm.c_version.trim()) filters.c_version = cloneForm.c_version.trim()
    const payload = {
      source_search_version: cloneForm.source_search_version,
      target_search_version: cloneForm.target_search_version.trim(),
      filters,
      replacements: cloneForm.replacements.filter((r) => r.field && r.find),
      dry_run: dryRun,
    }
    if (dryRun) {
      clonePreview.value = await codeQualityApi.projects.cloneVersion(payload)
      return
    }
    const pre = await codeQualityApi.projects.cloneVersion({ ...payload, dry_run: true })
    clonePreview.value = pre
    if (pre.source_count === 0) {
      ElMessage.warning('源版本下未找到符合条件的工程记录')
      return
    }
    await ElMessageBox.confirm(
      `确认克隆 ${pre.source_count} 条工程配置到版本 ${payload.target_search_version} 吗？`,
      '确认跨版本克隆',
      { type: 'warning' },
    )
    const res = await codeQualityApi.projects.cloneVersion(payload)
    ElMessage.success(`已克隆生成 ${res.created_count} 条工程配置`)
    cloneDialogVisible.value = false
    query.search_version = payload.target_search_version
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
      filters: batchDeleteScope.value === 'filter' ? buildFilterParams() : {},
      dry_run: false,
    }
    const pre = await codeQualityApi.projects.batchDelete({ ...payload, dry_run: true })
    if (pre.matched_count === 0) {
      ElMessage.warning('未命中任何记录')
      return
    }
    await ElMessageBox.confirm(
      `将永久删除 ${pre.matched_count} 条工程配置，确认继续？`,
      '危险操作确认',
      { type: 'error' },
    )
    const res = await codeQualityApi.projects.batchDelete(payload)
    ElMessage.success(`已删除 ${res.deleted_count} 条工程配置`)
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
    importResult.value = await codeQualityApi.projects.importCsv(selectedImportFile.value)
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
    await codeQualityApi.projects.exportCsv(buildFilterParams())
  } finally {
    exporting.value = false
  }
}

const groupDrawerVisible = ref(false)
const newGroupName = ref('')
const groupSubmitting = ref(false)

function openGroupDrawer() {
  groupDrawerVisible.value = true
  fetchSummaryGroups()
}

async function handleCreateGroup() {
  const name = newGroupName.value.trim()
  if (!name) return
  groupSubmitting.value = true
  try {
    await codeQualityApi.summaryGroups.create({ group_name: name })
    newGroupName.value = ''
    ElMessage.success('组件分组已新增')
    await fetchSummaryGroups()
  } finally {
    groupSubmitting.value = false
  }
}

async function handleDeleteGroup(id) {
  await codeQualityApi.summaryGroups.remove(id)
  ElMessage.success('已删除组件分组')
  await fetchSummaryGroups()
}

onMounted(async () => {
  if (route.query.search_version) query.search_version = String(route.query.search_version)
  if (route.query.whitebox_rule_set_id) {
    query.whitebox_rule_set_id = String(route.query.whitebox_rule_set_id)
  }
  await Promise.all([fetchSummaryGroups(), refreshAll()])
})
</script>

<style scoped>
.cq-page {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.summary-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  background: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 10px 14px;
}

.stat-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px;
  border-radius: 4px;
  background: #f3f4f6;
  cursor: pointer;
  font-size: 13px;
  border: 1px solid transparent;
}

.stat-chip:hover {
  border-color: #cbd5e1;
}

.stat-chip.active {
  border-color: #409eff;
}

.stat-danger {
  background: #fef2f2;
  color: #dc2626;
}

.stat-warn {
  background: #fffbeb;
  color: #d97706;
}

.stat-value {
  font-weight: 700;
  font-size: 15px;
}

.summary-spacer {
  flex: 1;
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.advanced-row {
  padding: 10px;
  background: #f8fafc;
  border-radius: 4px;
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

.cell-primary {
  font-weight: 500;
  color: #1f2937;
  line-height: 1.4;
}

.cell-sub {
  font-size: 12px;
  color: #6b7280;
  line-height: 1.3;
  word-break: break-all;
}

.muted-id {
  color: #9ca3af;
  font-size: 12px;
}

.rule-count-badge {
  margin-left: 4px;
  color: #6b7280;
}

.tag-group {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.inline-token-edit {
  display: flex;
  gap: 8px;
  width: 100%;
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

.clone-rule-btns {
  display: flex;
  align-items: center;
  gap: 12px;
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

.drawer-toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
</style>
