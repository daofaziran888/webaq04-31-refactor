#!/usr/bin/env python3
"""Probe built app: cache-free Chromium load of /, record script transfer sizes,
then visit /cross-module and /fault and count new script requests."""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8123"
EXE = "/usr/bin/chromium"

def main():
    responses = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EXE, args=["--no-sandbox", "--disable-dev-shm-usage"])
        context = browser.new_context()  # fresh, no cache
        page = context.new_page()

        def on_response(resp):
            try:
                h = resp.headers
                responses.append({
                    "url": resp.url,
                    "status": resp.status,
                    "resource_type": resp.request.resource_type,
                    "content_encoding": h.get("content-encoding"),
                    "content_length": h.get("content-length"),
                })
            except Exception as e:
                responses.append({"url": resp.url, "error": str(e)})

        page.on("response", on_response)

        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_selector("text=运营概览", timeout=10000)
        page.wait_for_timeout(500)

        timing = page.evaluate("""() => performance.getEntriesByType('resource').map(e => ({
            name: e.name, initiatorType: e.initiatorType,
            transferSize: e.transferSize, encodedBodySize: e.encodedBodySize,
            decodedBodySize: e.decodedBodySize
        }))""")

        scripts_after_overview = [r for r in responses if r["resource_type"] == "script"]
        print("=== after overview: responses (script) ===")
        for r in scripts_after_overview:
            print(json.dumps(r, ensure_ascii=False))
        print("=== timing entries ===")
        for t in timing:
            print(json.dumps(t, ensure_ascii=False))
        js_timing = [t for t in timing if t["name"].endswith(".js")]
        print("SUM transferSize js:", sum(t["transferSize"] for t in js_timing))
        print("SUM encodedBodySize js:", sum(t["encodedBodySize"] for t in js_timing))
        print("SUM decodedBodySize js:", sum(t["decodedBodySize"] for t in js_timing))

        # navigate to cross-module via SPA link (sidebar)
        page.click("a[href='/cross-module']")
        page.wait_for_selector("text=跨模块数据流", timeout=10000)
        page.wait_for_timeout(800)
        n_cross = len([r for r in responses if r["resource_type"] == "script"])
        print("script responses after cross-module:", n_cross)

        page.click("a[href='/fault']")
        page.wait_for_selector("[data-module='fault']", timeout=10000)
        page.wait_for_timeout(800)
        n_fault = len([r for r in responses if r["resource_type"] == "script"])
        print("script responses after fault:", n_fault)
        print("=== all script responses at end ===")
        for r in responses:
            if r["resource_type"] == "script":
                print(json.dumps(r, ensure_ascii=False))

        browser.close()

if __name__ == "__main__":
    main()
