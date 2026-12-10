<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div v-if="todoContext" class="todo-context" data-testid="todo-context" :data-receipt="todoContext.receiptId" :data-fault="todoContext.code">
      <div class="todo-context-head">
        <h3>抢修待办办理 · {{ todoContext.code }}</h3>
        <span class="todo-receipt-chip" data-testid="todo-receipt">{{ todoContext.receiptId }}</span>
        <span class="todo-state-chip" :data-state="contextState" data-testid="todo-state">{{ contextStateText }}</span>
      </div>
      <dl class="todo-context-meta">
        <dt>故障登记编号</dt><dd data-testid="todo-fault-code">{{ todoContext.code }}</dd>
        <dt>所在区段</dt><dd>{{ todoContext.segmentCode || '—' }}</dd>
        <dt>断点距离</dt><dd data-testid="todo-breakpoint">{{ todoContext.breakpoint || '—' }}</dd>
        <dt>发现时间</dt><dd>{{ todoContext.foundTime || '—' }}</dd>
      </dl>

      <div v-if="todoContext.materials.length" class="todo-materials" data-testid="todo-materials">
        <p class="todo-materials-title">关联抢修材料（{{ todoContext.materials.length }} 条）</p>
        <ul>
          <li v-for="material in todoContext.materials" :key="String(material.id)">
            {{ material['故障编号'] }} · {{ material['抢修方案'] || '未填写方案' }} · 状态「{{ material.status }}」
            <span v-if="String(material.status) !== '已确认'" class="material-unconfirmed">（从未确认，不能作为已办依据）</span>
          </li>
        </ul>
      </div>

      <div v-if="receipt?.confirmedAt" class="confirm-record" data-testid="confirm-record">
        首次抢修确认已生效：回执 {{ receipt.receiptId }}，生效时间 {{ formatTime(receipt.confirmedAt) }}
        <span v-if="receipt.confirmNote">；{{ receipt.confirmNote }}</span>
      </div>

      <div v-if="receipt?.delivery" class="delivery-record" data-testid="delivery-record">
        <strong>交付依据已备好</strong>
        <span data-testid="delivery-id">交付编号：{{ receipt.delivery.deliveryId }}</span>
        <p data-testid="delivery-basis">{{ receipt.delivery.basis }}</p>
        <span class="delivery-time">交付时间：{{ formatTime(receipt.delivery.deliveredAt) }}</span>
      </div>

      <div class="todo-actions">
        <button
          class="btn primary"
          type="button"
          data-testid="first-confirm"
          :disabled="flowBusy"
          @click="submitFirstConfirm"
        >首次抢修确认</button>
        <button
          class="btn"
          type="button"
          data-testid="deliver-repair"
          :disabled="flowBusy"
          @click="submitDelivery"
        >交付抢修</button>
        <span v-if="flowNotice" class="flow-notice" :class="{ 'flow-error': flowError }" data-testid="flow-notice">{{ flowNotice }}</span>
      </div>
    </div>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in rows"
          :key="String(row.id)"
          :data-testid="`row-${row.id}`"
          :data-status="String(row.status)"
          :data-focus="todoContext && Number(row.id) === todoContext.faultId ? 'true' : undefined"
          :class="{ 'focused-row': todoContext && Number(row.id) === todoContext.faultId }"
        >
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import {
  createEntry,
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/local-service'
import { confirmFirstRepair, deliverRepair, getRepairReceipt, type RepairReceipt } from '@/api/repair-flow'
import {
  buildRepairTodos,
  faultCodeOf,
  receiptIdForCode,
  resolveTodoContext,
  type RepairTodo,
} from '@/navigation/repair-entries'
import type { EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const route = useRoute()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})

// ---- 跨模块/概览统一入口带来的抢修待办上下文（每个工作台实例独立，互不串号） ----
const todoContext = ref<RepairTodo | null>(null)
const receipt = ref<RepairReceipt | null>(null)
const flowBusy = ref(false)
const flowNotice = ref('')
const flowError = ref(false)
let contextEpoch = 0

const contextState = computed(() => {
  if (receipt.value?.delivery) return 'delivered'
  if (receipt.value?.confirmedAt) return 'confirmed'
  return 'pending'
})
const contextStateText = computed(() => {
  if (contextState.value === 'delivered') return '已交付'
  if (contextState.value === 'confirmed') return '首次确认已生效'
  return '待首次抢修确认'
})

function formatTime(ms: number): string {
  return new Date(ms).toLocaleString('zh-CN', { hour12: false })
}

function initTodoContext(): void {
  const epoch = ++contextEpoch
  flowNotice.value = ''
  flowError.value = false
  receipt.value = null
  const ctx = resolveTodoContext(route.query as Record<string, unknown>)
  // 故障模块之外的路由不带待办上下文，保持普通工作台行为
  todoContext.value = props.moduleKey === 'fault' ? ctx ?? null : null
  if (todoContext.value) {
    receipt.value = getRepairReceipt(todoContext.value.receiptId) ?? null
  }
  // epoch 留给将来的异步上下文结果校验；当前所有落盘均同步生效
  void epoch
}

/** 行内动作（无深链上下文）时，按故障行还原同一笔待办与固定回执。 */
function todoForRow(row: EntryRow): RepairTodo {
  const existing = buildRepairTodos().find((todo) => todo.faultId === Number(row.id))
  if (existing) return existing
  const code = faultCodeOf(row)
  return {
    receiptId: receiptIdForCode(code),
    faultId: Number(row.id),
    code,
    segmentCode: String(row['区段编号'] ?? '').trim(),
    breakpoint: String(row['断点距离'] ?? '').trim(),
    foundTime: String(row['发现时间'] ?? '').trim(),
    faultStatus: String(row.status ?? ''),
    confirmed: false,
    delivered: false,
    materials: [],
    hasUnconfirmedMaterial: false,
  }
}

/** 首次抢修确认的统一落盘逻辑：回执幂等 + 故障状态推进 + 列表刷新。 */
async function runFirstConfirmFor(todo: RepairTodo): Promise<{ ok: boolean; message: string }> {
  // 1) 回执台账同步落盘：请求实际生效先于页面结果刷新，确认不会丢、也不会被后到的视图覆盖
  const result = confirmFirstRepair({
    receiptId: todo.receiptId,
    faultCode: todo.code,
    segmentCode: todo.segmentCode,
    breakpoint: todo.breakpoint,
    faultId: todo.faultId,
  })
  if (todoContext.value?.receiptId === todo.receiptId) receipt.value = result.receipt
  // 2) 故障定位记录同步推进到「已确认」，保持模块状态口径一致
  const actionResult = applyAction(meta.key, todo.faultId, '定位故障')
  if (!actionResult.ok) return { ok: false, message: actionResult.message }
  // 3) 刷新列表展示结果（既有请求序号守卫保证过期结果不覆盖当前视图）
  await reload()
  return { ok: true, message: result.message }
}

/** 交付的统一落盘逻辑：凭原确认幂等交付。 */
async function runDeliveryFor(todo: RepairTodo): Promise<{ ok: boolean; message: string }> {
  const result = deliverRepair({ receiptId: todo.receiptId })
  if (todoContext.value?.receiptId === todo.receiptId) receipt.value = result.receipt
  if (result.ok) await reload()
  return { ok: result.ok, message: result.message }
}

async function submitFirstConfirm(): Promise<void> {
  const ctx = todoContext.value
  if (!ctx || flowBusy.value) return
  flowBusy.value = true
  flowError.value = false
  flowNotice.value = ''
  try {
    const result = await runFirstConfirmFor(ctx)
    flowError.value = !result.ok
    flowNotice.value = result.message
  } catch (error) {
    flowError.value = true
    flowNotice.value = error instanceof Error ? error.message : '首次抢修确认失败'
  } finally {
    flowBusy.value = false
  }
}

async function submitDelivery(): Promise<void> {
  const ctx = todoContext.value
  if (!ctx || flowBusy.value) return
  flowBusy.value = true
  flowError.value = false
  flowNotice.value = ''
  try {
    const result = await runDeliveryFor(ctx)
    flowError.value = !result.ok
    flowNotice.value = result.message
  } catch (error) {
    flowError.value = true
    flowNotice.value = error instanceof Error ? error.message : '交付失败'
  } finally {
    flowBusy.value = false
  }
}

watch(
  () => route.query,
  () => initTodoContext(),
)

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    // 故障定位行内的两个跨模块流转动作走统一回执/交付台账（幂等、可核对）。
    if (meta.key === 'fault' && (action === '首次抢修确认' || action === '交付抢修')) {
      const todo = todoForRow(row)
      const result = action === '首次抢修确认' ? await runFirstConfirmFor(todo) : await runDeliveryFor(todo)
      if (!result.ok) throw new Error(result.message)
      return
    }
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(() => {
  initTodoContext()
  void reload()
})
</script>

<style scoped>
.todo-context {
  background: #fff;
  border: 1px solid var(--border);
  border-left: 4px solid var(--brand);
  border-radius: 10px;
  padding: 14px 16px;
  margin: 12px 0 16px;
}
.todo-context-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;
}
.todo-context-head h3 {
  margin: 0;
  font-size: 16px;
}
.todo-receipt-chip {
  font-family: monospace;
  font-size: 12px;
  background: #eef2f7;
  border-radius: 6px;
  padding: 2px 8px;
}
.todo-state-chip {
  font-size: 12px;
  border-radius: 999px;
  padding: 2px 10px;
  background: #fff3cd;
  color: #8a6d3b;
}
.todo-state-chip[data-state='confirmed'] {
  background: #d1e7dd;
  color: #0f5132;
}
.todo-state-chip[data-state='delivered'] {
  background: #cfe2ff;
  color: #084298;
}
.todo-context-meta {
  display: grid;
  grid-template-columns: 96px 1fr 96px 1fr;
  gap: 6px 12px;
  margin: 0 0 10px;
  font-size: 13px;
}
.todo-context-meta dt {
  color: var(--muted);
}
.todo-context-meta dd {
  margin: 0;
  min-width: 0;
  word-break: break-all;
}
.todo-materials {
  border-top: 1px dashed var(--border);
  padding-top: 8px;
  margin-bottom: 10px;
  font-size: 13px;
}
.todo-materials-title {
  margin: 0 0 4px;
  font-weight: 600;
}
.todo-materials ul {
  margin: 0;
  padding-left: 18px;
}
.material-unconfirmed {
  color: #b42318;
}
.confirm-record,
.delivery-record {
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
  margin-bottom: 8px;
}
.confirm-record {
  background: #eaf6ee;
  color: #0f5132;
}
.delivery-record {
  background: #eef4ff;
  color: #084298;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.delivery-record p {
  margin: 0;
}
.delivery-time {
  font-size: 12px;
  opacity: 0.8;
}
.todo-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 6px;
}
.flow-notice {
  font-size: 13px;
  color: #0f5132;
}
.flow-error {
  color: #b42318;
}
.data-table tr.focused-row td {
  background: #e8f0fe;
}
@media (max-width: 720px) {
  .todo-context-meta {
    grid-template-columns: 84px 1fr;
  }
}
</style>
