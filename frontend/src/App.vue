<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">光缆巡检记录</h1>
      <nav class="nav-list">
        <RouterLink
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :data-testid="item.testId"
        >
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">登记光缆区段与杆塔信息，管理光时域测试与故障定位，生成巡线报告与统计。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
import { NAV_ITEMS as navItems } from '@/navigation/nav-items'
</script>
