import http from './http'

export const buildCheckApi = {
  groups: {
    list(params = {}) {
      return http.get('/build-check/groups/', { params })
    },
    listAll(params = {}) {
      return http.get('/build-check/groups/', { params: { ...params, all: 'true' } })
    },
    create(payload) {
      return http.post('/build-check/groups/', payload)
    },
    update(id, payload) {
      return http.patch(`/build-check/groups/${id}/`, payload)
    },
    remove(id) {
      return http.delete(`/build-check/groups/${id}/`)
    },
  },
  projects: {
    list(params = {}) {
      return http.get('/build-check/projects/', { params })
    },
    create(payload) {
      return http.post('/build-check/projects/', payload)
    },
    update(id, payload) {
      return http.patch(`/build-check/projects/${id}/`, payload)
    },
    remove(id) {
      return http.delete(`/build-check/projects/${id}/`)
    },
    batchBindRules(payload) {
      return http.post('/build-check/projects/batch-bind-rules/', payload)
    },
    summaries(projectId, params = {}) {
      return http.get(`/build-check/projects/${projectId}/summaries/`, { params })
    },
  },
  alerts: {
    overview(params = {}) {
      return http.get('/build-check/alerts/', { params })
    },
    summaryIssues(summaryId, params = {}) {
      return http.get(`/build-check/summaries/${summaryId}/issues/`, { params })
    },
  },
  whitelistRules: {
    list(params = {}) {
      return http.get('/build-check/whitelist-rules/', { params })
    },
    create(payload) {
      return http.post('/build-check/whitelist-rules/', payload)
    },
    update(id, payload) {
      return http.patch(`/build-check/whitelist-rules/${id}/`, payload)
    },
    remove(id) {
      return http.delete(`/build-check/whitelist-rules/${id}/`)
    },
    batchBindProjects(payload) {
      return http.post('/build-check/whitelist-rules/batch-bind-projects/', payload)
    },
  },
}
