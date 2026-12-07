import http from './http'

export const authApi = {
  login(username, password) {
    return http.post('/auth/token/', { username, password })
  },
  getMe() {
    return http.get('/auth/me/')
  },
  healthCheck() {
    return http.get('/health/')
  },
}
