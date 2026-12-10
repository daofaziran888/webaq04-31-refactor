import type { EntryRow } from '@/data/types'

export const MODULE = 'stats'
export const ENTITY = '统计数据'
export const NAME = '统计数据'
export const OPERATION_TERM = "提交统计"
export const FIELDS = ["统计月份", "巡线里程", "故障次数", "登记编号", "负责人", "生效版本", "附注"]
export const REQUIRED_FIELDS = ["统计月份", "巡线里程", "故障次数"]
export const STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
export const ACTION_RULES: Record<string, string> = {"提交统计": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}

export function validate(values: Record<string, string>): string[] {
  return REQUIRED_FIELDS.filter((field) => !values[field]?.trim())
}

export function actionTarget(action: string): string | undefined {
  return ACTION_RULES[action]
}

export function domainSnapshot(rows: EntryRow[]) {
  return {
    module: MODULE,
    entity: ENTITY,
    artifact: `${ENTITY}状态记录`,
    count: rows.length,
    abnormal: rows.filter((row) => row.abnormal).length,
    byStatus: Object.fromEntries(
      STATUS_ORDER.map((status) => [status, rows.filter((row) => row.status === status).length]),
    ),
  }
}
