import { MODULES } from '@/data/modules'

/**
 * 全站导航的唯一写法：
 * 前两个是跨页面入口（运营概览、跨模块数据流），其后是 18 个共享工作台模块。
 * App 侧边栏与各入口跳转都以这里为准，避免重复维护两份页面入口。
 */
export interface NavItem {
  label: string
  path: string
  testId?: string
}

export const SPECIAL_NAV_ITEMS: NavItem[] = [
  { label: '运营概览', path: '/', testId: 'nav-overview' },
  { label: '跨模块数据流', path: '/cross-module', testId: 'nav-cross-module' },
]

export const MODULE_NAV_ITEMS: NavItem[] = MODULES.map((meta) => ({
  label: meta.name,
  path: `/${meta.key}`,
  testId: `nav-${meta.key}`,
}))

export const NAV_ITEMS: NavItem[] = [...SPECIAL_NAV_ITEMS, ...MODULE_NAV_ITEMS]
