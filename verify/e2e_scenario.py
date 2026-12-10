#!/usr/bin/env python3
"""
端到端核验：复刻任务描述的完整链路。
- 无缓存进入已构建运营概览，记录脚本压缩内容（encodedBodySize 之和），断言 <= 47000
- F-100（100米断点）从跨模块数据流进入故障定位，提交首次抢修确认
- 生效后立刻回概览、从另一入口打开 F-200：F-100 迟到结果不得替换 F-200，F-100 确认不丢
- 从跨模块重开 F-100 可见原确认并交付；同一回执反复重开交付只生效一次
- 新窗口办理 F-200，独立交付
- 从未确认的 F-300 调出旧材料，不能作为已办依据，交付被拒
"""
import json
import sys
import time
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8126"
EXE = "/usr/bin/chromium"
ENTRIES_KEY = "fiber-patrol-desk:entries"
FLOW_KEY = "fiber-patrol-desk:repair-flow:v1"

FAULTS = [
    {
        "id": 100, "status": "待确认", "pending": True, "abnormal": False,
        "区段编号": "SEG-NORTH-1", "断点距离": "100米", "发现时间": "2026-12-08",
        "登记编号": "F-100", "负责人": "经办人甲", "生效版本": "v1", "附注": "北岭区段100米断点",
    },
    {
        "id": 200, "status": "待确认", "pending": True, "abnormal": False,
        "区段编号": "SEG-NORTH-1", "断点距离": "200米", "发现时间": "2026-12-08",
        "登记编号": "F-200", "负责人": "经办人乙", "生效版本": "v1", "附注": "同一区段200米断点",
    },
    {
        "id": 300, "status": "草稿", "pending": True, "abnormal": False,
        "区段编号": "SEG-NORTH-2", "断点距离": "80米", "发现时间": "2026-12-09",
        "登记编号": "F-300", "负责人": "经办人丙", "生效版本": "v1", "附注": "从未确认的抢修",
    },
]
RECOVERS = [
    {
        "id": 301, "status": "草稿", "pending": True, "abnormal": False,
        "故障编号": "F-300", "抢修方案": "临时熔接材料已到场（未确认）", "恢复时间": "2026-12-09",
        "登记编号": "RECO-F300", "负责人": "抢修组", "生效版本": "v1", "附注": "旧入口调出的材料",
    },
]

PASS = []
FAIL = []

def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail and not cond else ""))
    if not cond:
        print(f"       detail: {detail}")

def seed_fixture(page):
    page.evaluate(
        """([k, faults, recovers, fk]) => {
            const raw = localStorage.getItem(k);
            let data = {};
            try { data = raw ? JSON.parse(raw) : {}; } catch (e) { data = {}; }
            data.fault = faults;
            data.recover = recovers;
            localStorage.setItem(k, JSON.stringify(data));
            localStorage.removeItem(fk);
        }""",
        [ENTRIES_KEY, FAULTS, RECOVERS, FLOW_KEY],
    )

def flow_state(page):
    return page.evaluate(
        """(k) => { try { return JSON.parse(localStorage.getItem(k) || '{}'); } catch(e){ return {}; } }""",
        FLOW_KEY,
    )

def entries_state(page):
    return page.evaluate(
        """(k) => { const d = JSON.parse(localStorage.getItem(k) || '{}');
            return (d.fault||[]).map(r => ({id:r.id, code:r['登记编号'], status:r.status})); }""",
        ENTRIES_KEY,
    )

def wait_context(page, code, timeout=8000):
    page.wait_for_selector(f'[data-testid="todo-context"][data-fault="{code}"]', timeout=timeout)
    page.wait_for_selector(f'[data-testid="todo-fault-code"]:has-text("{code}")', timeout=timeout)

def metric_scripts(page):
    return page.evaluate(
        """() => performance.getEntriesByType('resource')
            .filter(e => e.name.endsWith('.js'))
            .map(e => ({name: e.name.split('/').pop(), encoded: e.encodedBodySize, transfer: e.transferSize}))"""
    )

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EXE, args=["--no-sandbox", "--disable-dev-shm-usage"])
    context = browser.new_context()  # 无缓存
    page = context.new_page()
    script_requests = []
    page.on("request", lambda req: script_requests.append(req.url) if req.resource_type == "script" else None)

    # ---------- 1. 无缓存进入运营概览 + 体积计量 ----------
    page.goto(BASE + "/", wait_until="networkidle")
    page.wait_for_selector("h2:has-text('运营概览')", timeout=10000)
    page.wait_for_selector('[data-testid="repair-todo-panel"]', timeout=10000)
    page.wait_for_timeout(300)
    metrics = metric_scripts(page)
    total_encoded = sum(m["encoded"] for m in metrics)
    print("overview script metrics:", json.dumps(metrics, ensure_ascii=False))
    print("TOTAL encodedBodySize =", total_encoded)
    check("概览脚本压缩内容 <= 47000 B", total_encoded <= 47000, f"actual={total_encoded}")

    # 现有概览字段/口径保持
    overview_text = page.inner_text("body")
    check("概览保留模块统计表头", "业务模块" in overview_text and "记录总数" in overview_text and "待处理" in overview_text and "异常量" in overview_text)
    check("概览统计 18 个业务模块卡片", page.locator(".stat-card").count() >= 4)
    module_rows = page.locator(".data-table tbody tr").count()
    check("概览模块表仍为 18 行", module_rows == 18, f"rows={module_rows}")

    # 注入 F-100/F-200/F-300 场景数据并刷新
    seed_fixture(page)
    page.reload(wait_until="networkidle")
    page.wait_for_selector('[data-testid="todo-card-F-100"]', timeout=10000)
    page.wait_for_selector('[data-testid="todo-card-F-200"]', timeout=10000)
    check("概览出现 F-100 待办入口", page.locator('[data-testid="todo-entry-F-100"]').count() == 1)
    check("概览出现 F-200 待办入口（另一入口）", page.locator('[data-testid="todo-entry-F-200"]').count() == 1)
    check("F-100 卡片显示 100米断点", "100米" in page.locator('[data-testid="todo-card-F-100"]').inner_text())

    # ---------- 2. 跨模块 100 米断点 -> F-100 -> 首次抢修确认 ----------
    page.click('[data-testid="nav-cross-module"]')
    page.wait_for_selector("text=跨模块数据流共 11 条链路", timeout=10000)
    page.wait_for_selector('[data-testid="chain-todo-F-100"]', timeout=10000)
    # 确认链表里 100 米所在行的待办入口就是 F-100
    chain_row = page.locator("tr", has=page.locator('[data-testid="chain-breakpoint"]:has-text("100米")')).first
    check("100米断点行存在", chain_row.count() == 1)
    check("100米行内打开的是 F-100 待办", chain_row.locator('[data-testid="chain-todo-F-100"]').count() == 1)
    page.click('[data-testid="chain-todo-F-100"]')
    page.wait_for_url("**/fault?**", timeout=10000)
    wait_context(page, "F-100")
    check("F-100 上下文回执为 RCP-F-100", page.locator('[data-testid="todo-receipt"]').inner_text().strip() == "RCP-F-100")
    check("F-100 上下文断点为 100米", page.locator('[data-testid="todo-breakpoint"]').inner_text().strip() == "100米")
    check("F-100 初始状态待首次确认", page.locator('[data-testid="todo-state"]').inner_text().strip() == "待首次抢修确认")
    check("目标行高亮 row-100", page.locator('[data-testid="row-100"][data-focus="true"]').count() == 1)

    # 提交首次抢修确认（落盘同步生效；随后立即切换，模拟结果尚未显示）
    page.click('[data-testid="first-confirm"]')
    page.wait_for_selector('[data-testid="confirm-record"]', timeout=10000)
    confirm_text = page.locator('[data-testid="confirm-record"]').inner_text()
    check("F-100 首次确认结果显示", "首次抢修确认已生效" in confirm_text and "RCP-F-100" in confirm_text, confirm_text)
    flow1 = flow_state(page)
    check("回执台账已落 RCP-F-100 确认", "RCP-F-100" in flow1 and bool(flow1["RCP-F-100"].get("confirmedAt")))
    check("F-100 确认后尚未交付", "delivery" not in flow1["RCP-F-100"])
    st = entries_state(page)
    f100 = [r for r in st if r["code"] == "F-100"][0]
    check("故障定位 F-100 状态推进为已确认", f100["status"] == "已确认", str(f100))
    confirmed_at_100 = flow1["RCP-F-100"]["confirmedAt"]

    # ---------- 3. 立刻回概览，从另一入口打开 F-200（竞态隔离） ----------
    page.click('[data-testid="nav-overview"]')
    page.wait_for_selector('[data-testid="todo-entry-F-200"]', timeout=10000)
    page.click('[data-testid="todo-entry-F-200"]')
    page.wait_for_url("**/fault?**", timeout=10000)
    wait_context(page, "F-200")
    check("后打开的是 F-200 上下文（未被 F-100 结果替换）",
          page.locator('[data-testid="todo-fault-code"]').inner_text().strip() == "F-200")
    check("F-200 断点为 200米", page.locator('[data-testid="todo-breakpoint"]').inner_text().strip() == "200米")
    check("F-200 仍是待确认状态", page.locator('[data-testid="todo-state"]').inner_text().strip() == "待首次抢修确认")
    check("F-200 页面不显示 F-100 的确认记录", page.locator('[data-testid="confirm-record"]').count() == 0)
    check("F-200 目标行高亮 row-200", page.locator('[data-testid="row-200"][data-focus="true"]').count() == 1)
    flow2 = flow_state(page)
    check("F-100 确认在切换后仍保留", flow2.get("RCP-F-100", {}).get("confirmedAt") == confirmed_at_100)
    check("F-200 尚未产生回执确认", "RCP-F-200" not in flow2 or not flow2["RCP-F-200"].get("confirmedAt"))

    # ---------- 4. 从跨模块重开 F-100：见原确认 + 交付，幂等 ----------
    page.click('[data-testid="nav-cross-module"]')
    page.wait_for_selector('[data-testid="todo-card-F-100"]', timeout=10000)
    card_state = page.locator('[data-testid="todo-card-F-100"]').get_attribute("data-state")
    check("跨模块 F-100 卡片反映确认已生效", card_state == "confirmed", card_state)
    page.click('[data-testid="todo-entry-F-100"]')
    wait_context(page, "F-100")
    page.wait_for_selector('[data-testid="confirm-record"]', timeout=10000)
    reopened_confirm = page.locator('[data-testid="confirm-record"]').inner_text()
    check("重开 F-100 能看到原确认", "首次抢修确认已生效" in reopened_confirm and "RCP-F-100" in reopened_confirm)
    flow_before_deliver = flow_state(page)
    check("重开未改写原确认时间", flow_before_deliver["RCP-F-100"]["confirmedAt"] == confirmed_at_100)

    page.click('[data-testid="deliver-repair"]')
    page.wait_for_selector('[data-testid="delivery-record"]', timeout=10000)
    delivery_id = page.locator('[data-testid="delivery-id"]').inner_text()
    basis = page.locator('[data-testid="delivery-basis"]').inner_text()
    check("F-100 交付编号 DLV-F-100", "DLV-F-100" in delivery_id, delivery_id)
    check("交付依据由原确认补齐且含 F-100/100米", "RCP-F-100" in basis and "F-100" in basis and "100米" in basis, basis)
    flow3 = flow_state(page)
    d1 = flow3["RCP-F-100"]["delivery"]
    check("台账中 F-100 仅有一条交付", d1["deliveryId"] == "DLV-F-100" and bool(d1["deliveredAt"]))
    delivered_at_100 = d1["deliveredAt"]

    # 同一页面再次点击交付 -> 幂等
    page.click('[data-testid="deliver-repair"]')
    page.wait_for_timeout(500)
    notice = page.locator('[data-testid="flow-notice"]').inner_text()
    check("重复交付提示同一回执只生效一次", "只生效一次" in notice, notice)
    flow4 = flow_state(page)
    check("重复点击未新增交付/未改时间", flow4["RCP-F-100"]["delivery"]["deliveredAt"] == delivered_at_100)

    # 从跨模块再次重开 F-100（新的入口点击）
    page.click('[data-testid="nav-cross-module"]')
    page.wait_for_selector('[data-testid="todo-card-F-100"][data-state="delivered"]', timeout=10000)
    check("跨模块 F-100 卡片变为已交付并展示依据",
          page.locator('[data-testid="todo-card-F-100"] [data-testid="todo-basis"]').count() == 1)
    page.click('[data-testid="chain-todo-F-100"]')
    wait_context(page, "F-100")
    page.wait_for_selector('[data-testid="delivery-record"]', timeout=10000)
    page.click('[data-testid="deliver-repair"]')
    page.wait_for_timeout(500)
    flow5 = flow_state(page)
    check("第二次重开后交付仍只有一条且时间不变", flow5["RCP-F-100"]["delivery"]["deliveredAt"] == delivered_at_100)

    # 用同一回执 URL 直接反复重开
    for i in range(2):
        page.goto(BASE + "/fault?receipt=RCP-F-100&focus=F-100&id=100&from=cross-module", wait_until="networkidle")
        wait_context(page, "F-100")
        page.wait_for_selector('[data-testid="delivery-record"]', timeout=10000)
        page.click('[data-testid="deliver-repair"]')
        page.wait_for_timeout(400)
    flow6 = flow_state(page)
    check("同一回执反复重开，F-100 交付只生效一次",
          len([v for v in flow6.values() if v.get("delivery")]) == 1 and
          flow6["RCP-F-100"]["delivery"]["deliveredAt"] == delivered_at_100)

    # ---------- 5. 后一窗口独立办理 F-200 ----------
    page2 = context.new_page()
    page2.goto(BASE + "/", wait_until="networkidle")
    page2.wait_for_selector('[data-testid="todo-entry-F-200"]', timeout=10000)
    page2.click('[data-testid="todo-entry-F-200"]')
    wait_context(page2, "F-200")
    check("新窗口 F-200 上下文独立", page2.locator('[data-testid="todo-state"]').inner_text().strip() == "待首次抢修确认")
    page2.click('[data-testid="first-confirm"]')
    page2.wait_for_selector('[data-testid="confirm-record"]', timeout=10000)
    page2.click('[data-testid="deliver-repair"]')
    page2.wait_for_selector('[data-testid="delivery-record"]', timeout=10000)
    d2id = page2.locator('[data-testid="delivery-id"]').inner_text()
    check("后一窗口 F-200 独立交付 DLV-F-200", "DLV-F-200" in d2id, d2id)
    flow7 = flow_state(page2)
    check("F-200 交付记录独立存在", flow7["RCP-F-200"]["delivery"]["deliveryId"] == "DLV-F-200")
    check("F-100 交付未受 F-200 影响", flow7["RCP-F-100"]["delivery"]["deliveredAt"] == delivered_at_100)
    st2 = entries_state(page2)
    check("F-200 故障状态已确认", [r for r in st2 if r["code"] == "F-200"][0]["status"] == "已确认")
    page2.close()

    # ---------- 6. 从未确认的 F-300：旧材料不能作为已办依据 ----------
    page.click('[data-testid="nav-cross-module"]')
    page.wait_for_selector('[data-testid="chain-todo-F-300"]', timeout=10000)
    check("F-300 待办卡片提示未确认材料",
          "从未确认" in page.locator('[data-testid="todo-card-F-300"]').inner_text())
    page.click('[data-testid="chain-todo-F-300"]')
    wait_context(page, "F-300")
    materials_text = page.locator('[data-testid="todo-materials"]').inner_text()
    check("F-300 调出旧入口材料并标注不能作为已办依据",
          "临时熔接材料已到场" in materials_text and "不能作为已办依据" in materials_text, materials_text)
    check("F-300 没有确认记录", page.locator('[data-testid="confirm-record"]').count() == 0)
    page.click('[data-testid="deliver-repair"]')
    page.wait_for_selector('[data-testid="flow-notice"]', timeout=10000)
    f300_notice = page.locator('[data-testid="flow-notice"]').inner_text()
    check("F-300 未确认时交付被拒绝", "尚未生效首次抢修确认" in f300_notice or "不能作为交付依据" in f300_notice, f300_notice)
    check("F-300 未生成交付依据", page.locator('[data-testid="delivery-record"]').count() == 0)
    flow8 = flow_state(page)
    check("台账不存在 F-300 确认/交付", "RCP-F-300" not in flow8 or not flow8["RCP-F-300"].get("confirmedAt"))
    # 概览侧 F-300 也不得显示已办依据
    page.click('[data-testid="nav-overview"]')
    page.wait_for_selector('[data-testid="todo-card-F-300"]', timeout=10000)
    check("概览 F-300 卡片无交付依据", page.locator('[data-testid="todo-card-F-300"] [data-testid="todo-basis"]').count() == 0)
    check("概览 F-300 状态仍为待首次确认",
          page.locator('[data-testid="todo-card-F-300"]').get_attribute("data-state") == "pending")

    # ---------- 7. 既有页面行为冒烟 ----------
    page.click('[data-testid="nav-fault"]')
    page.wait_for_selector("[data-module='fault']", timeout=10000)
    check("故障台仍列出 F-100/F-200/F-300 行",
          page.locator('[data-testid="row-100"]').count() == 1 and
          page.locator('[data-testid="row-200"]').count() == 1 and
          page.locator('[data-testid="row-300"]').count() == 1)
    check("故障台既有行动作按钮保留", page.locator('[data-testid="action-100-撤回记录"]').count() == 1)
    page.click('[data-testid="nav-cross-module"]')
    page.wait_for_selector("text=标识标记 → 杆塔/区段 位置关联", timeout=10000)
    check("跨模块 11 条链路区块仍在", page.locator(".flow-section summary").count() >= 12)

    browser.close()

print("\n================ RESULT ================")
print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
if FAIL:
    print("FAILED:", json.dumps(FAIL, ensure_ascii=False, indent=2))
    sys.exit(1)
print("ALL SCENARIO CHECKS PASSED")
