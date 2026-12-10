import { MODULE_BY_KEY } from '@/data/modules'
import { allRows } from '@/data/local-store'
import type { OverviewResult } from '@/data/types'

/**
 * 运营概览专用的数据聚合：只读取各模块条目做总量/待处理/异常统计。
 * 单独成模块，使登记、动作流转、导出等工作台服务只随故障/模块工作台按需加载，
 * 概览首屏脚本保持精简；统计口径与原 local-service.loadOverview 完全一致。
 */
export function loadOverview(): OverviewResult {
  const rows = allRows()
  const modules = [...MODULE_BY_KEY.values()].map((meta) => {
    const entries = rows[meta.key] ?? []
    return {
      name: meta.name,
      created: entries.length,
      pending: entries.filter((row) => row.pending).length,
      abnormal: entries.filter((row) => row.abnormal).length,
    }
  })
  const cards = [
    { label: '业务模块', value: modules.length },
    { label: '登记总量', value: modules.reduce((sum, item) => sum + item.created, 0) },
    { label: '待处理', value: modules.reduce((sum, item) => sum + item.pending, 0) },
    { label: '异常量', value: modules.reduce((sum, item) => sum + item.abnormal, 0) },
  ]
  return { cards, modules }
}
