#!/usr/bin/env python3
"""补充核验：不经深链，直接在故障台行内用标准动作按钮办理（testid 约定），
以及通过登记弹窗新建 F-100/F-200 后待办入口自动出现。"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8127"
EXE = "/usr/bin/chromium"
ENTRIES_KEY = "fiber-patrol-desk:entries"
FLOW_KEY = "fiber-patrol-desk:repair-flow:v1"

FAULTS = [
    {"id": 100, "status": "待确认", "pending": True, "abnormal": False,
     "区段编号": "SEG-NORTH-1", "断点距离": "100米", "发现时间": "2026-12-08",
     "登记编号": "F-100", "负责人": "甲", "生效版本": "v1", "附注": "x"},
]
RECOVERS = []

def flow(page):
    return page.evaluate("(k)=>JSON.parse(localStorage.getItem(k)||'{}')", FLOW_KEY)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE, args=["--no-sandbox", "--disable-dev-shm-usage"])
    ctx = b.new_context()
    page = ctx.new_page()
    page.goto(BASE + "/", wait_until="networkidle")
    page.evaluate(
        """([k,f,r,fk])=>{const d={fault:f,recover:r};localStorage.setItem(k,JSON.stringify(d));localStorage.removeItem(fk);}""",
        [ENTRIES_KEY, FAULTS, RECOVERS, FLOW_KEY],
    )

    # --- 行内标准动作路径（无深链上下文） ---
    page.goto(BASE + "/fault", wait_until="networkidle")
    page.wait_for_selector("[data-module='fault']")
    page.wait_for_selector('[data-testid="row-100"]')
    assert page.locator('[data-testid="action-100-首次抢修确认"]').count() == 1, "row first-confirm button missing"
    assert page.locator('[data-testid="action-100-交付抢修"]').count() == 1, "row deliver button missing"
    assert page.locator('[data-testid="todo-context"]').count() == 0, "no context card without query"

    page.click('[data-testid="action-100-首次抢修确认"]')
    page.wait_for_timeout(800)
    f = flow(page)
    assert "RCP-F-100" in f and f["RCP-F-100"].get("confirmedAt"), f
    row_status = page.locator('[data-testid="row-100"] td').nth(7).inner_text()
    print("row-100 status cell:", row_status)
    assert row_status.strip() == "已确认", row_status
    foot_err = page.locator(".page-foot .error-text").count()
    print("footer errors:", foot_err)

    page.click('[data-testid="action-100-交付抢修"]')
    page.wait_for_timeout(800)
    f = flow(page)
    assert f["RCP-F-100"]["delivery"]["deliveryId"] == "DLV-F-100", f
    t1 = f["RCP-F-100"]["delivery"]["deliveredAt"]
    page.click('[data-testid="action-100-交付抢修"]')
    page.wait_for_timeout(500)
    f = flow(page)
    assert f["RCP-F-100"]["delivery"]["deliveredAt"] == t1, "row repeat deliver not idempotent"
    print("ROW-ACTION PATH OK")

    # --- 深链重开能看到行内动作产生的原确认与交付 ---
    page.goto(BASE + "/cross-module", wait_until="networkidle")
    page.wait_for_selector('[data-testid="chain-todo-F-100"]')
    page.click('[data-testid="chain-todo-F-100"]')
    page.wait_for_selector('[data-testid="todo-context"][data-fault="F-100"]')
    page.wait_for_selector('[data-testid="confirm-record"]', timeout=8000)
    page.wait_for_selector('[data-testid="delivery-record"]', timeout=8000)
    print("DEEP-REOPEN AFTER ROW ACTION OK")

    # --- UI 登记路径：新建 F-200（同区段 200米），待办入口出现 ---
    page.goto(BASE + "/fault", wait_until="networkidle")
    page.wait_for_selector('[data-testid="open-create"]')
    page.click('[data-testid="open-create"]')
    page.wait_for_selector('[data-testid="create-区段编号"]')
    page.fill('[data-testid="create-区段编号"]', "SEG-NORTH-1")
    page.fill('[data-testid="create-断点距离"]', "200米")
    page.fill('[data-testid="create-发现时间"]', "2026-12-10")
    page.fill('[data-testid="create-登记编号"]', "F-200")
    page.fill('[data-testid="create-负责人"]', "经办人乙")
    page.click('[data-testid="submit-create"]')
    page.wait_for_selector('[data-testid="create-modal"]', state="detached", timeout=8000)
    page.wait_for_timeout(500)
    ids = page.evaluate("""(k)=>JSON.parse(localStorage.getItem(k)).fault.map(r=>({id:r.id,code:r['登记编号'],bp:r['断点距离']}))""", ENTRIES_KEY)
    print("faults after create:", json.dumps(ids, ensure_ascii=False))
    assert any(r["code"] == "F-200" and r["bp"] == "200米" for r in ids), ids

    page.goto(BASE + "/", wait_until="networkidle")
    page.wait_for_selector('[data-testid="todo-card-F-200"]', timeout=8000)
    page.wait_for_selector('[data-testid="todo-entry-F-200"]')
    card_text = page.locator('[data-testid="todo-card-F-200"]').inner_text()
    assert "200米" in card_text, card_text
    print("UI-CREATE TODO ENTRY OK")

    b.close()
print("SUPPLEMENTARY CHECKS PASSED")
