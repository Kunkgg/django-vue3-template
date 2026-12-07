import http from './http'

export const notesApi = {
  list(params = {}) {
    return http.get('/notes/', { params })
  },
  create(payload) {
    return http.post('/notes/', payload)
  },
  update(id, payload) {
    return http.patch(`/notes/${id}/`, payload)
  },
  remove(id) {
    return http.delete(`/notes/${id}/`)
  },
}
