import http from './http'

function downloadBlob(url, params = {}, fallbackFilename = 'export.csv') {
  return http
    .get(url, {
      params,
      responseType: 'blob',
    })
    .then((blob) => {
      const objectUrl = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = fallbackFilename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(objectUrl)
    })
}

export const codeQualityApi = {
  summaryGroups: {
    list(params = {}) {
      return http.get('/code-quality/summary-groups/', { params })
    },
    listAll(params = {}) {
      return http.get('/code-quality/summary-groups/', { params: { ...params, all: 'true' } })
    },
    create(payload) {
      return http.post('/code-quality/summary-groups/', payload)
    },
    update(id, payload) {
      return http.patch(`/code-quality/summary-groups/${id}/`, payload)
    },
    remove(id) {
      return http.delete(`/code-quality/summary-groups/${id}/`)
    },
  },
  projects: {
    list(params = {}) {
      return http.get('/code-quality/projects/', { params })
    },
    filterOptions(params = {}) {
      return http.get('/code-quality/projects/filter-options/', { params })
    },
    create(payload) {
      return http.post('/code-quality/projects/', payload)
    },
    update(id, payload) {
      return http.patch(`/code-quality/projects/${id}/`, payload)
    },
    remove(id) {
      return http.delete(`/code-quality/projects/${id}/`)
    },
    batchUpdate(payload) {
      return http.post('/code-quality/projects/batch-update/', payload)
    },
    batchReplace(payload) {
      return http.post('/code-quality/projects/batch-replace/', payload)
    },
    batchDelete(payload) {
      return http.post('/code-quality/projects/batch-delete/', payload)
    },
    cloneVersion(payload) {
      return http.post('/code-quality/projects/clone-version/', payload)
    },
    exportCsv(params = {}) {
      return downloadBlob('/code-quality/projects/export-csv/', params, 'code_quality_projects.csv')
    },
    downloadTemplate() {
      return downloadBlob(
        '/code-quality/projects/import-template/',
        {},
        'code_quality_projects_template.csv',
      )
    },
    importCsv(file) {
      const formData = new FormData()
      formData.append('file', file)
      return http.post('/code-quality/projects/import-csv/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    },
  },
  rules: {
    list(params = {}) {
      return http.get('/code-quality/rules/', { params })
    },
    filterOptions(params = {}) {
      return http.get('/code-quality/rules/filter-options/', { params })
    },
    ruleSets(params = {}) {
      return http.get('/code-quality/rules/rule-sets/', { params })
    },
    create(payload) {
      return http.post('/code-quality/rules/', payload)
    },
    update(autoId, payload) {
      return http.patch(`/code-quality/rules/${autoId}/`, payload)
    },
    remove(autoId) {
      return http.delete(`/code-quality/rules/${autoId}/`)
    },
    batchUpdate(payload) {
      return http.post('/code-quality/rules/batch-update/', payload)
    },
    batchReplace(payload) {
      return http.post('/code-quality/rules/batch-replace/', payload)
    },
    batchDelete(payload) {
      return http.post('/code-quality/rules/batch-delete/', payload)
    },
    clone(payload) {
      return http.post('/code-quality/rules/clone/', payload)
    },
    cleanupExpired(payload = {}) {
      return http.post('/code-quality/rules/cleanup-expired/', payload)
    },
    exportCsv(params = {}) {
      return downloadBlob('/code-quality/rules/export-csv/', params, 'rule_base.csv')
    },
    downloadTemplate() {
      return downloadBlob('/code-quality/rules/import-template/', {}, 'rule_base_template.csv')
    },
    importCsv(file) {
      const formData = new FormData()
      formData.append('file', file)
      return http.post('/code-quality/rules/import-csv/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    },
  },
}
