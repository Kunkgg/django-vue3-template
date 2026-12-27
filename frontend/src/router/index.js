import { createRouter, createWebHistory } from 'vue-router'
import { tokenStorage } from '@/api/http'
import MainLayout from '@/layouts/MainLayout.vue'
import LoginView from '@/views/LoginView.vue'
import NotesView from '@/views/NotesView.vue'
import PlaygroundView from '@/views/PlaygroundView.vue'
import BuildCheckView from '@/views/BuildCheckView.vue'
import AlertQueryView from '@/views/AlertQueryView.vue'
import CodeQualityProjectsView from '@/views/CodeQualityProjectsView.vue'
import RuleBaseView from '@/views/RuleBaseView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { title: '登录', public: true },
    },
    {
      path: '/',
      component: MainLayout,
      redirect: '/notes',
      children: [
        {
          path: 'notes',
          name: 'notes',
          component: NotesView,
          meta: { title: '实验笔记' },
        },
        {
          path: 'build-check',
          name: 'build-check',
          component: BuildCheckView,
          meta: { title: '工程配置管理' },
        },
        {
          path: 'build-check/alerts',
          name: 'build-check-alerts',
          component: AlertQueryView,
          meta: { title: '告警查询' },
        },
        {
          path: 'code-quality/projects',
          name: 'code-quality-projects',
          component: CodeQualityProjectsView,
          meta: { title: 'CQ 工程配置' },
        },
        {
          path: 'code-quality/rules',
          name: 'code-quality-rules',
          component: RuleBaseView,
          meta: { title: '基线规则管理' },
        },
        {
          path: 'playground',
          name: 'playground',
          component: PlaygroundView,
          meta: { title: 'Playground 实验区' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/notes',
    },
  ],
})

router.beforeEach((to) => {
  const hasToken = Boolean(tokenStorage.getAccess())
  if (!to.meta.public && !hasToken) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.name === 'login' && hasToken) {
    return { name: 'notes' }
  }
  return true
})

export default router
