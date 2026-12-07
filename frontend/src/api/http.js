import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

const ACCESS_KEY = 'demo_access_token'
const REFRESH_KEY = 'demo_refresh_token'

export const tokenStorage = {
  getAccess: () => localStorage.getItem(ACCESS_KEY) || '',
  getRefresh: () => localStorage.getItem(REFRESH_KEY) || '',
  setTokens(access, refresh) {
    if (access) localStorage.setItem(ACCESS_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const http = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

http.interceptors.request.use((config) => {
  const token = tokenStorage.getAccess()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let refreshPromise = null

http.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    const originalRequest = error.config
    const status = error.response?.status

    // Attempt transparent token refresh on 401 (avoid infinite loop on auth endpoints)
    if (
      status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/auth/token/')
    ) {
      const refresh = tokenStorage.getRefresh()
      if (refresh) {
        originalRequest._retry = true
        try {
          if (!refreshPromise) {
            refreshPromise = axios
              .post('/api/auth/token/refresh/', { refresh })
              .then((res) => {
                tokenStorage.setTokens(res.data.access, null)
                return res.data.access
              })
              .finally(() => {
                refreshPromise = null
              })
          }
          const newAccess = await refreshPromise
          originalRequest.headers.Authorization = `Bearer ${newAccess}`
          return http(originalRequest)
        } catch {
          tokenStorage.clear()
          router.push('/login')
          return Promise.reject(error)
        }
      } else {
        tokenStorage.clear()
        router.push('/login')
        return Promise.reject(error)
      }
    }

    const data = error.response?.data
    let detail = data?.detail || (typeof data === 'string' ? data : null)
    if (!detail && data && typeof data === 'object') {
      const firstKey = Object.keys(data)[0]
      const firstVal = data[firstKey]
      if (Array.isArray(firstVal) && firstVal.length > 0) {
        detail = String(firstVal[0])
      } else if (typeof firstVal === 'string') {
        detail = firstVal
      }
    }
    ElMessage.error(detail || error.message || '请求失败')
    return Promise.reject(error)
  },
)

export default http
