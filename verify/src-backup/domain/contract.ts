import type { EntryRow } from '@/data/types'

export const MODULE = 'contract'
export const ENTITY = '巡线合同'
export const NAME = '巡线合同'
export const OPERATION_TERM = "登记合同"
export const FIELDS = ["合同文档号", "巡线范围", "服务商名", "登记编号", "负责人", "生效版本", "附注"]
export const REQUIRED_FIELDS = ["合同文档号", "巡线范围", "服务商名"]
export const STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
export const ACTION_RULES: Record<string, string> = {"登记合同": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}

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
