/**
 * 领域规则统一入口（构建期精简版）。
 *
 * 各模块的字段、必填前三列与动作流转目标以 `src/data/modules.ts` 的模块元数据为
 * 唯一运行时来源（18 个 `src/domain/<模块>.ts` 仍保留模块级规则与单测入口，
 * 内容与元数据一致）。工作台与本地服务只通过本入口取 validate / actionTarget，
 * 避免把各模块的展示型快照样板打进首屏脚本。
 */
import { MODULE_BY_KEY } from '@/data/modules'
import type { EntryRow } from '@/data/types'

export interface DomainRules {
  validate: (values: Record<string, string>) => string[]
  actionTarget: (action: string) => string | undefined
  domainSnapshot?: (rows: EntryRow[]) => Record<string, unknown>
}

export function domainFor(key: string): DomainRules {
  const meta = MODULE_BY_KEY.get(key)
  if (!meta) throw new Error(`没有登记名为 ${key} 的本地领域模块`)
  return {
    validate(values: Record<string, string>): string[] {
      // 每个模块的必填项都是 fields 的前三列（与 domain/<模块>.ts 的 REQUIRED_FIELDS 一致）。
      return meta.fields.slice(0, 3).filter((field) => !values[field]?.trim())
    },
    actionTarget(action: string): string | undefined {
      return meta.actionTargets[action]
    },
  }
}
