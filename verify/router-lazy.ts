import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'

// 跨模块看板与 18 个模块共用工作台按需加载：
// 无缓存进入运营概览时只加载概览与统一导航/回执层；
// 进入跨模块数据流或故障定位时才拉取对应页面脚本。
const CrossModulePanel = () => import('@/views/CrossModulePanel.vue')
const WorkbenchView = () => import('@/views/WorkbenchView.vue')

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/cross-module', name: 'cross-module', component: CrossModulePanel },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
