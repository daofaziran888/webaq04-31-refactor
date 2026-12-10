/**
 * 运营概览与跨模块数据流共用的「抢修待办」导航写法。
 *
 * 两个入口（Overview、CrossModulePanel）都通过本模块生成待办、构造跳转地址，
 * 并共用 RepairTodoList / RepairTodoLink 组件，避免各写一套入口与回执参数。
 * 待办本身由跨模块数据流从故障定位数据生成，办理仍跳转到故障定位工作台。
 */
import type { RouteLocationRaw } from 'vue-router'

import { listRows } from '@/data/local-store'
import type { EntryRow } from '@/data/types'
import { getRepairReceipt, type RepairReceipt } from '@/api/repair-flow'

export type TodoSource = 'overview' | 'cross-module' | 'fault'

export interface RepairTodo {
  /** 固定回执号，同一笔故障无论从哪个入口打开都相同 */
  receiptId: string
  /** 故障行 id */
  faultId: number
  /** 故障登记编号（缺省回退区段编号 / 行号） */
  code: string
  segmentCode: string
  breakpoint: string
  foundTime: string
  faultStatus: string
  /** 台账中的首次确认（若已生效） */
  receipt?: RepairReceipt
  confirmed: boolean
  delivered: boolean
  deliveryId?: string
  deliveryBasis?: string
  /** 关联的抢修记录材料（可能只是草稿/待确认） */
  materials: EntryRow[]
  /** 是否存在「从未确认」的抢修材料——这种材料不能作为已办依据 */
  hasUnconfirmedMaterial: boolean
}

/** 故障的业务编号：优先登记编号，其次区段编号，最后用行 id 兜底，保证同区段两笔故障不串号。 */
export function faultCodeOf(row: EntryRow): string {
  const registered = String(row['登记编号'] ?? '').trim()
  if (registered) return registered
  const segment = String(row['区段编号'] ?? '').trim()
  if (segment) return segment
  return `FAULT-${row.id}`
}

export function receiptIdForCode(code: string): string {
  return `RCP-${code}`
}

/** 在故障行中按焦点编号/回执编号解析目标行（登记编号、区段编号、行 id 都可命中）。 */
export function findFaultRow(focus: string | undefined, receiptId?: string): EntryRow | undefined {
  const faults = listRows('fault')
  const token = (focus ?? '').trim()
  const receiptCode = receiptId?.startsWith('RCP-') ? receiptId.slice(4) : ''
  const candidates = [token, receiptCode].filter(Boolean)
  if (candidates.length === 0) return undefined
  return (
    faults.find((row) => candidates.some((c) => String(row['登记编号'] ?? '').trim() === c)) ||
    faults.find((row) => candidates.some((c) => String(row['区段编号'] ?? '').trim() === c)) ||
    faults.find((row) => candidates.some((c) => String(row.id) === c)) ||
    faults.find((row) => candidates.some((c) => String(row['登记编号'] ?? '').includes(c) || String(row['区段编号'] ?? '').includes(c)))
  )
}

function linkedMaterials(fault: EntryRow, code: string): EntryRow[] {
  const segment = String(fault['区段编号'] ?? '').trim()
  return listRows('recover').filter((rec) => {
    const faultNo = String(rec['故障编号'] ?? '').trim()
    return !!faultNo && (faultNo === code || (!!segment && faultNo === segment))
  })
}

/** 从当前数据生成全部抢修待办（按故障行顺序）。 */
export function buildRepairTodos(): RepairTodo[] {
  const faults = listRows('fault')
  return faults.map((fault) => {
    const code = faultCodeOf(fault)
    const receiptId = receiptIdForCode(code)
    const receipt = getRepairReceipt(receiptId)
    const materials = linkedMaterials(fault, code)
    const hasUnconfirmedMaterial = materials.some((m) => String(m.status) !== '已确认')
    return {
      receiptId,
      faultId: Number(fault.id),
      code,
      segmentCode: String(fault['区段编号'] ?? '').trim(),
      breakpoint: String(fault['断点距离'] ?? '').trim(),
      foundTime: String(fault['发现时间'] ?? '').trim(),
      faultStatus: String(fault.status ?? ''),
      receipt,
      confirmed: !!receipt?.confirmedAt,
      delivered: !!receipt?.delivery,
      deliveryId: receipt?.delivery?.deliveryId,
      deliveryBasis: receipt?.delivery?.basis,
      materials,
      hasUnconfirmedMaterial,
    }
  })
}

export function findRepairTodo(codeOrReceipt: string): RepairTodo | undefined {
  const todos = buildRepairTodos()
  const code = codeOrReceipt.startsWith('RCP-') ? codeOrReceipt.slice(4) : codeOrReceipt
  return todos.find((todo) => todo.code === code || todo.receiptId === codeOrReceipt)
}

/** 两个入口统一使用的跳转地址写法：故障定位工作台 + 回执/焦点/来源参数。 */
export function repairTodoLocation(todo: Pick<RepairTodo, 'receiptId' | 'code' | 'faultId'>, from: TodoSource): RouteLocationRaw {
  return {
    path: '/fault',
    query: {
      receipt: todo.receiptId,
      focus: todo.code,
      id: String(todo.faultId),
      from,
    },
  }
}

/** 从路由 query 还原待办上下文（工作台深链打开时使用）。 */
export function resolveTodoContext(query: Record<string, unknown>): RepairTodo | undefined {
  const receipt = typeof query.receipt === 'string' ? query.receipt : undefined
  const focus = typeof query.focus === 'string' ? query.focus : undefined
  const id = typeof query.id === 'string' ? Number(query.id) : undefined
  const row = (id && listRows('fault').find((r) => Number(r.id) === id)) || findFaultRow(focus, receipt)
  if (!row) return undefined
  const todo = buildRepairTodos().find((item) => item.faultId === Number(row.id))
  if (todo) return todo
  const code = faultCodeOf(row)
  return {
    receiptId: receipt || receiptIdForCode(code),
    faultId: Number(row.id),
    code,
    segmentCode: String(row['区段编号'] ?? '').trim(),
    breakpoint: String(row['断点距离'] ?? '').trim(),
    foundTime: String(row['发现时间'] ?? '').trim(),
    faultStatus: String(row.status ?? ''),
    confirmed: false,
    delivered: false,
    materials: linkedMaterials(row, code),
    hasUnconfirmedMaterial: false,
  }
}
