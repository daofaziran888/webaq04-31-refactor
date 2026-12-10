<template>
  <section class="todo-panel" data-testid="repair-todo-panel" :data-source="source">
    <header class="todo-panel-head">
      <div>
        <h3>抢修待办</h3>
        <p class="page-desc">跨模块数据流按断点生成的抢修待办，统一经此入口交由故障定位办理；回执与交付依据两个入口互通。</p>
      </div>
      <button class="btn ghost" type="button" data-testid="todo-refresh" @click="refresh">刷新待办</button>
    </header>
    <div v-if="todos.length" class="todo-grid">
      <article
        v-for="todo in todos"
        :key="todo.receiptId"
        class="todo-card"
        :data-testid="`todo-card-${todo.code}`"
        :data-receipt="todo.receiptId"
        :data-state="todo.delivered ? 'delivered' : todo.confirmed ? 'confirmed' : 'pending'"
      >
        <div class="todo-card-top">
          <span class="todo-code" data-testid="todo-code">{{ todo.code }}</span>
          <span class="todo-badge" :class="badgeClass(todo)" data-testid="todo-state">{{ badgeText(todo) }}</span>
        </div>
        <dl class="todo-meta">
          <dt>所在区段</dt><dd>{{ todo.segmentCode || '—' }}</dd>
          <dt>断点距离</dt><dd data-testid="todo-breakpoint">{{ todo.breakpoint || '—' }}</dd>
          <dt>回执号</dt><dd class="todo-receipt-no" data-testid="todo-receipt">{{ todo.receiptId }}</dd>
        </dl>
        <p v-if="todo.hasUnconfirmedMaterial && !todo.confirmed" class="todo-material-hint" data-testid="todo-material-hint">
          已有关联抢修材料但从未确认，不能作为已办依据
        </p>
        <p v-if="todo.deliveryBasis" class="todo-basis" data-testid="todo-basis">交付依据：{{ todo.deliveryBasis }}</p>
        <RouterLink
          class="btn primary todo-open"
          :to="repairTodoLocation(todo, source)"
          :data-testid="`todo-entry-${todo.code}`"
          :aria-label="`打开 ${todo.code} 抢修待办（${todo.receiptId}）`"
        >
          {{ todo.delivered ? '重开核对交付' : todo.confirmed ? '继续办理交付' : '前往故障定位办理' }}
        </RouterLink>
      </article>
    </div>
    <p v-else class="empty-state">暂无抢修待办</p>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { buildRepairTodos, repairTodoLocation, type RepairTodo, type TodoSource } from '@/navigation/repair-entries'

const props = defineProps<{ source: TodoSource }>()

const todos = ref<RepairTodo[]>([])

function refresh() {
  todos.value = buildRepairTodos()
}

function badgeText(todo: RepairTodo): string {
  if (todo.delivered) return '已交付'
  if (todo.confirmed) return '首次确认已生效'
  return '待首次确认'
}

function badgeClass(todo: RepairTodo): string {
  if (todo.delivered) return 'badge-delivered'
  if (todo.confirmed) return 'badge-confirmed'
  return 'badge-pending'
}

onMounted(refresh)

defineExpose({ refresh })
</script>

<style scoped>
.todo-panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 16px;
  margin: 14px 0;
}
.todo-panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 10px;
}
.todo-panel-head h3 {
  margin: 0;
  font-size: 16px;
}
.todo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 12px;
}
.todo-card {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
  background: #fafbfc;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.todo-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.todo-code {
  font-weight: 700;
  font-size: 15px;
}
.todo-badge {
  font-size: 12px;
  border-radius: 999px;
  padding: 2px 10px;
  white-space: nowrap;
}
.badge-pending { background: #fff3cd; color: #8a6d3b; }
.badge-confirmed { background: #d1e7dd; color: #0f5132; }
.badge-delivered { background: #cfe2ff; color: #084298; }
.todo-meta {
  display: grid;
  grid-template-columns: 72px 1fr;
  gap: 4px 8px;
  margin: 0;
  font-size: 12px;
}
.todo-meta dt { color: var(--muted); }
.todo-meta dd { margin: 0; min-width: 0; word-break: break-all; }
.todo-receipt-no { font-family: monospace; }
.todo-material-hint {
  margin: 0;
  font-size: 12px;
  color: #b42318;
  background: #fdecea;
  border-radius: 6px;
  padding: 6px 8px;
}
.todo-basis {
  margin: 0;
  font-size: 12px;
  color: #0f5132;
  background: #eaf6ee;
  border-radius: 6px;
  padding: 6px 8px;
}
.todo-open {
  margin-top: auto;
  text-align: center;
  text-decoration: none;
  font-size: 13px;
}
</style>
