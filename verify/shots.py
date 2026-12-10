#!/usr/bin/env python3
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8127"
OUT = "/workspace/verify/shots"
import os
os.makedirs(OUT, exist_ok=True)

FAULTS = [
    {"id": 100, "status": "已确认", "pending": False, "abnormal": False,
     "区段编号": "SEG-NORTH-1", "断点距离": "100米", "发现时间": "2026-12-08",
     "登记编号": "F-100", "负责人": "经办人甲", "生效版本": "v1", "附注": "北岭区段100米断点"},
    {"id": 200, "status": "待确认", "pending": True, "abnormal": False,
     "区段编号": "SEG-NORTH-1", "断点距离": "200米", "发现时间": "2026-12-08",
     "登记编号": "F-200", "负责人": "经办人乙", "生效版本": "v1", "附注": "同一区段200米断点"},
    {"id": 300, "status": "草稿", "pending": True, "abnormal": False,
     "区段编号": "SEG-NORTH-2", "断点距离": "80米", "发现时间": "2026-12-09",
     "登记编号": "F-300", "负责人": "经办人丙", "生效版本": "v1", "附注": "从未确认的抢修"},
]
RECOVERS = [
    {"id": 301, "status": "草稿", "pending": True, "abnormal": False,
     "故障编号": "F-300", "抢修方案": "临时熔接材料已到场（未确认）", "恢复时间": "2026-12-09",
     "登记编号": "RECO-F300", "负责人": "抢修组", "生效版本": "v1", "附注": "旧入口调出的材料"},
]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox", "--disable-dev-shm-usage"])
    ctx = b.new_context(viewport={"width": 1440, "height": 1000})
    page = ctx.new_page()
    page.goto(BASE + "/", wait_until="networkidle")
    page.evaluate(
        """([k,f,r,fk])=>{localStorage.setItem(k,JSON.stringify({fault:f,recover:r}));
          localStorage.setItem(fk, JSON.stringify({
            'RCP-F-100': {receiptId:'RCP-F-100',faultId:100,faultCode:'F-100',segmentCode:'SEG-NORTH-1',breakpoint:'100米',
              confirmedAt: Date.now()-3600000,
              delivery:{deliveryId:'DLV-F-100',basis:'凭回执 RCP-F-100 已生效的首次抢修确认补齐交付依据：故障 F-100（区段 SEG-NORTH-1），断点 100米 的抢修已实际交付。',deliveredAt:Date.now()-1800000}}
          }));}""",
        ["fiber-patrol-desk:entries", FAULTS, RECOVERS, "fiber-patrol-desk:repair-flow:v1"],
    )
    page.goto(BASE + "/", wait_until="networkidle")
    page.wait_for_selector('[data-testid="todo-card-F-100"]')
    page.screenshot(path=f"{OUT}/01-overview-todos.png", full_page=True)

    page.click('[data-testid="nav-cross-module"]')
    page.wait_for_selector("text=标识标记 → 杆塔/区段 位置关联")
    page.screenshot(path=f"{OUT}/02-cross-module-top.png")
    # scroll to chain section
    page.locator("details", has_text="故障定位 → 抢修记录").scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.screenshot(path=f"{OUT}/03-cross-chain.png")

    page.goto(BASE + "/fault?receipt=RCP-F-100&focus=F-100&id=100&from=cross-module", wait_until="networkidle")
    page.wait_for_selector('[data-testid="delivery-record"]')
    page.screenshot(path=f"{OUT}/04-fault-f100-delivered.png", full_page=True)

    page.goto(BASE + "/fault?receipt=RCP-F-300&focus=F-300&id=300&from=cross-module", wait_until="networkidle")
    page.wait_for_selector('[data-testid="todo-materials"]')
    page.screenshot(path=f"{OUT}/05-fault-f300-blocked.png", full_page=True)

    page.goto(BASE + "/desk.html", wait_until="networkidle")
    page.wait_for_selector("text=现场路线图册")
    page.click("#open")
    page.wait_for_selector("#profile li")
    page.screenshot(path=f"{OUT}/06-desk-atlas.png")
    b.close()
print("screenshots done")
