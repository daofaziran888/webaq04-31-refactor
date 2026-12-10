/**
 * 跨模块抢修待办的回执与交付台账。
 *
 * 跨模块数据流 / 运营概览两个入口共用同一套回执：
 * - 同一笔故障（登记编号）对应固定回执号 RCP-<编号>，两个入口、反复重开都拿到同一张回执；
 * - 「首次抢修确认」在回执上落一次生效确认，重复提交不覆盖原确认；
 * - 「交付抢修」凭已生效的确认生成交付依据，按回执幂等，同一回执只交付一次；
 * - 从未确认的抢修材料（草稿/待确认的抢修记录）不会写入本台账，不能作为已办依据。
 *
 * 数据持久化在独立 localStorage 键，与业务条目键互不影响；
 * 其它标签页写入时通过 storage 事件同步内存态。
 */
import { ref } from 'vue'

export const REPAIR_FLOW_KEY = 'fiber-patrol-desk:repair-flow:v1'

export interface RepairDelivery {
  /** 交付编号：按回执确定性生成，保证同一回执重复交付只生效一次 */
  deliveryId: string
  /** 交付依据文本，由原首次确认回执补齐 */
  basis: string
  deliveredAt: number
}

export interface RepairReceipt {
  /** 回执号，例如 RCP-F-100 */
  receiptId: string
  /** 故障行数字 id（localStorage 条目 id），用于精确定位 */
  faultId?: number
  /** 故障登记编号，例如 F-100 */
  faultCode: string
  /** 所在区段编号 */
  segmentCode: string
  /** 断点距离，例如 100米 */
  breakpoint: string
  /** 首次抢修确认实际生效时间（毫秒）；缺省表示尚未确认 */
  confirmedAt?: number
  /** 确认时的备注 */
  confirmNote?: string
  /** 交付记录；存在即表示已交付，且全台账只有这一条 */
  delivery?: RepairDelivery
}

type ReceiptMap = Record<string, RepairReceipt>

function readStorage(): ReceiptMap {
  if (typeof window === 'undefined' || !window.localStorage) return {}
  try {
    const raw = window.localStorage.getItem(REPAIR_FLOW_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw) as ReceiptMap
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {}
  }
}

const receipts = ref<ReceiptMap>(readStorage())

function persist(): void {
  if (typeof window === 'undefined' || !window.localStorage) return
  window.localStorage.setItem(REPAIR_FLOW_KEY, JSON.stringify(receipts.value))
}

/** 跨标签页同步：其它窗口改了回执台账时，本窗口刷新内存态。 */
if (typeof window !== 'undefined') {
  window.addEventListener('storage', (event) => {
    if (event.key === REPAIR_FLOW_KEY) {
      receipts.value = readStorage()
    }
  })
}

export function getRepairReceipt(receiptId: string): RepairReceipt | undefined {
  return receipts.value[receiptId]
}

export function listRepairReceipts(): RepairReceipt[] {
  return Object.values(receipts.value)
}

export function syncRepairFlowFromStorage(): void {
  receipts.value = readStorage()
}

export interface ConfirmInput {
  receiptId: string
  faultCode: string
  segmentCode: string
  breakpoint: string
  faultId?: number
  note?: string
  /** 可注入时钟，便于测试 */
  now?: number
}

export interface FlowMutationResult {
  ok: boolean
  receipt: RepairReceipt
  /** true 表示本次调用首次写入；false 表示命中既有回执（幂等重放） */
  created: boolean
  message: string
}

/**
 * 提交首次抢修确认。请求「实际生效」以本函数同步落盘为准：
 * 即使页面结果稍后才刷新，确认也已经持久化，不会丢失。
 */
export function confirmFirstRepair(input: ConfirmInput): FlowMutationResult {
  const existing = receipts.value[input.receiptId]
  if (existing?.confirmedAt) {
    return {
      ok: true,
      receipt: existing,
      created: false,
      message: `回执 ${input.receiptId} 的首次抢修确认已生效，保留原确认，不重复登记`,
    }
  }
  const receipt: RepairReceipt = {
    receiptId: input.receiptId,
    faultId: input.faultId ?? existing?.faultId,
    faultCode: input.faultCode || existing?.faultCode || input.receiptId,
    segmentCode: input.segmentCode || existing?.segmentCode || '',
    breakpoint: input.breakpoint || existing?.breakpoint || '',
    confirmedAt: input.now ?? Date.now(),
    confirmNote: input.note,
    delivery: existing?.delivery,
  }
  receipts.value = { ...receipts.value, [receipt.receiptId]: receipt }
  persist()
  return {
    ok: true,
    receipt,
    created: true,
    message: `首次抢修确认已生效，回执号 ${receipt.receiptId}`,
  }
}

export function buildDeliveryBasis(receipt: RepairReceipt, nowLabel?: string): string {
  const confirmedLabel = nowLabel ?? new Date(receipt.confirmedAt ?? Date.now()).toLocaleString('zh-CN', { hour12: false })
  return `凭回执 ${receipt.receiptId} 已生效的首次抢修确认（${confirmedLabel}）补齐交付依据：故障 ${receipt.faultCode}${
    receipt.segmentCode ? `（区段 ${receipt.segmentCode}）` : ''
  }${receipt.breakpoint ? `，断点 ${receipt.breakpoint}` : ''} 的抢修已实际交付。`
}

export interface DeliverInput {
  receiptId: string
  /** 可选的交付依据补充说明；缺省时由原确认自动补齐 */
  basis?: string
  now?: number
}

/**
 * 凭已生效的首次确认交付抢修。幂等：
 * - 没有首次确认 → 拒绝，不产生任何交付记录（未确认材料不能作为已办依据）；
 * - 已有交付 → 原样返回既有交付，交付只生效一次。
 */
export function deliverRepair(input: DeliverInput): FlowMutationResult & { delivery?: RepairDelivery } {
  const receipt = receipts.value[input.receiptId]
  if (!receipt || !receipt.confirmedAt) {
    const placeholder: RepairReceipt = receipt ?? {
      receiptId: input.receiptId,
      faultCode: input.receiptId.replace(/^RCP-/, ''),
      segmentCode: '',
      breakpoint: '',
    }
    return {
      ok: false,
      receipt: placeholder,
      created: false,
      message: `回执 ${input.receiptId} 尚未生效首次抢修确认，未确认的材料不能作为交付依据`,
    }
  }
  if (receipt.delivery) {
    return {
      ok: true,
      receipt,
      created: false,
      delivery: receipt.delivery,
      message: `回执 ${input.receiptId} 的抢修已交付（交付编号 ${receipt.delivery.deliveryId}），同一回执只生效一次`,
    }
  }
  const deliveredAt = input.now ?? Date.now()
  const delivery: RepairDelivery = {
    deliveryId: `DLV-${receipt.receiptId.replace(/^RCP-/, '')}`,
    basis: input.basis?.trim() || buildDeliveryBasis(receipt),
    deliveredAt,
  }
  const updated: RepairReceipt = { ...receipt, delivery }
  receipts.value = { ...receipts.value, [receipt.receiptId]: updated }
  persist()
  return {
    ok: true,
    receipt: updated,
    created: true,
    delivery,
    message: `抢修已交付，交付编号 ${delivery.deliveryId}，交付依据已随原确认备好`,
  }
}

/** 仅供测试/重置使用：清空回执台账。 */
export function resetRepairFlow(): void {
  receipts.value = {}
  if (typeof window !== 'undefined' && window.localStorage) {
    window.localStorage.removeItem(REPAIR_FLOW_KEY)
  }
}
