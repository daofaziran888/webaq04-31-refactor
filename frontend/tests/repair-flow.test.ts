// @ts-nocheck
/**
 * 抢修回执 / 交付台账与统一待办导航的关键断言：
 * - 同一故障固定回执号，重复确认保留原确认
 * - 未确认不能交付；同一回执交付幂等只生效一次
 * - 待办编号在同区段两笔故障之间不串号
 */
import { beforeEach, describe, expect, it } from 'vitest'

import {
  confirmFirstRepair,
  deliverRepair,
  resetRepairFlow,
  getRepairReceipt,
} from '@/api/repair-flow'
import {
  buildRepairTodos,
  faultCodeOf,
  receiptIdForCode,
  repairTodoLocation,
} from '@/navigation/repair-entries'

describe('抢修回执台账 — 首次确认幂等', () => {
  beforeEach(() => resetRepairFlow())

  it('同一故障编号生成固定回执号', () => {
    expect(receiptIdForCode('F-100')).toBe('RCP-F-100')
    const row = { id: 100, '登记编号': 'F-100', '区段编号': 'SEG-1' }
    expect(faultCodeOf(row)).toBe('F-100')
    // 同区段另一笔
    const row2 = { id: 200, '登记编号': 'F-200', '区段编号': 'SEG-1' }
    expect(faultCodeOf(row2)).toBe('F-200')
    expect(receiptIdForCode(faultCodeOf(row))).not.toBe(receiptIdForCode(faultCodeOf(row2)))
  })

  it('首次确认落盘后重复提交不覆盖原确认时间', () => {
    const first = confirmFirstRepair({
      receiptId: 'RCP-F-100', faultCode: 'F-100', segmentCode: 'SEG-1',
      breakpoint: '100米', faultId: 100, now: 1000,
    })
    expect(first.created).toBe(true)
    expect(first.receipt.confirmedAt).toBe(1000)

    const second = confirmFirstRepair({
      receiptId: 'RCP-F-100', faultCode: 'F-100', segmentCode: 'SEG-1',
      breakpoint: '100米', faultId: 100, now: 2000,
    })
    expect(second.created).toBe(false)
    expect(second.receipt.confirmedAt).toBe(1000)
    expect(getRepairReceipt('RCP-F-100')?.confirmedAt).toBe(1000)
  })
})

describe('交付 — 凭原确认且按回执幂等', () => {
  beforeEach(() => resetRepairFlow())

  it('从未确认的回执交付被拒绝且不产生交付记录', () => {
    const result = deliverRepair({ receiptId: 'RCP-F-300', now: 100 })
    expect(result.ok).toBe(false)
    expect(result.message).toContain('尚未生效首次抢修确认')
    expect(getRepairReceipt('RCP-F-300')?.delivery).toBeUndefined()
  })

  it('确认后交付一次，重复交付返回同一条交付', () => {
    confirmFirstRepair({
      receiptId: 'RCP-F-100', faultCode: 'F-100', segmentCode: 'SEG-1',
      breakpoint: '100米', faultId: 100, now: 1000,
    })
    const d1 = deliverRepair({ receiptId: 'RCP-F-100', now: 5000 })
    expect(d1.ok).toBe(true)
    expect(d1.created).toBe(true)
    expect(d1.delivery?.deliveryId).toBe('DLV-F-100')
    expect(d1.delivery?.deliveredAt).toBe(5000)
    expect(d1.delivery?.basis).toContain('RCP-F-100')

    const d2 = deliverRepair({ receiptId: 'RCP-F-100', now: 9999 })
    expect(d2.ok).toBe(true)
    expect(d2.created).toBe(false)
    expect(d2.delivery?.deliveredAt).toBe(5000)
    expect(getRepairReceipt('RCP-F-100')?.delivery?.deliveryId).toBe('DLV-F-100')
  })

  it('F-100 与 F-200 的交付互不影响', () => {
    confirmFirstRepair({ receiptId: 'RCP-F-100', faultCode: 'F-100', segmentCode: 'SEG-1', breakpoint: '100米', now: 1 })
    confirmFirstRepair({ receiptId: 'RCP-F-200', faultCode: 'F-200', segmentCode: 'SEG-1', breakpoint: '200米', now: 2 })
    deliverRepair({ receiptId: 'RCP-F-100', now: 10 })
    deliverRepair({ receiptId: 'RCP-F-200', now: 20 })
    expect(getRepairReceipt('RCP-F-100')?.delivery?.deliveryId).toBe('DLV-F-100')
    expect(getRepairReceipt('RCP-F-200')?.delivery?.deliveryId).toBe('DLV-F-200')
  })
})

describe('统一导航写法', () => {
  it('两个入口生成相同结构的故障定位深链', () => {
    const todo = { receiptId: 'RCP-F-100', code: 'F-100', faultId: 100 }
    const fromCross = repairTodoLocation(todo, 'cross-module')
    const fromOverview = repairTodoLocation(todo, 'overview')
    expect(fromCross.path).toBe('/fault')
    expect(fromCross.query).toMatchObject({ receipt: 'RCP-F-100', focus: 'F-100', id: '100', from: 'cross-module' })
    expect(fromOverview.query).toMatchObject({ receipt: 'RCP-F-100', focus: 'F-100', id: '100', from: 'overview' })
  })

  it('种子数据也能生成待办且编号唯一', () => {
    const todos = buildRepairTodos()
    expect(todos.length).toBeGreaterThan(0)
    const ids = todos.map((t) => t.receiptId)
    expect(new Set(ids).size).toBe(ids.length)
  })
})
