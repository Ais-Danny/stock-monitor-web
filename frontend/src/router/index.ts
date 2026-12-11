import { createRouter, createWebHashHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/watchlist' },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: '登录', public: true, plain: true },
    },
    {
      path: '/change-password',
      name: 'change-password',
      component: () => import('@/views/ChangePasswordView.vue'),
      meta: { title: '修改密码', plain: true },
    },
    {
      path: '/watchlist',
      name: 'watchlist',
      component: () => import('@/views/WatchlistView.vue'),
      meta: { title: '自选行情', subtitle: '实时行情 · 梯队标记 · 一键详情' },
    },
    {
      path: '/ladder',
      name: 'ladder',
      component: () => import('@/views/LadderView.vue'),
      meta: { title: '连板梯队', subtitle: '涨停 / 连板 / 首板 / 炸板 · 实时封单与情绪' },
    },
    {
      path: '/auction',
      name: 'auction',
      component: () => import('@/views/AuctionView.vue'),
      meta: { title: '昨日涨停 · 今日竞价', subtitle: '高开抢筹还是低开核按钮' },
    },
    {
      path: '/history',
      name: 'history',
      component: () => import('@/views/HistoryView.vue'),
      meta: { title: '历史复盘', subtitle: '回看任意交易日的连板梯队' },
    },
    {
      path: '/emotion',
      name: 'emotion',
      component: () => import('@/views/EmotionView.vue'),
      meta: { title: '情绪周期', subtitle: '涨停家数 · 炸板率 · 最高板 · 晋级率' },
    },
    {
      path: '/ranking',
      name: 'ranking',
      component: () => import('@/views/RankingView.vue'),
      meta: { title: '市场异动', subtitle: '全市场 5 分钟涨速榜' },
    },
    {
      path: '/admin/users',
      name: 'admin-users',
      component: () => import('@/views/AdminUsersView.vue'),
      meta: { title: '用户管理', subtitle: '管理员创建账号 / 禁用 / 重置密码', requiresAdmin: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/watchlist' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.bootstrap()
  const isPublic = to.meta.public === true

  if (isPublic && auth.isAuthenticated) {
    return auth.mustChangePassword ? { name: 'change-password' } : { name: 'watchlist' }
  }
  if (!isPublic && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (auth.isAuthenticated && auth.mustChangePassword && to.name !== 'change-password') {
    return { name: 'change-password' }
  }
  if (to.meta.requiresAdmin && !auth.isAdmin) {
    useUiStore().notify('需要管理员权限', 'warning')
    return { name: 'watchlist' }
  }
  return true
})

export default router
