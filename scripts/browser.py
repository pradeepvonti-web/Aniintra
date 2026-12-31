"""Run against the throwaway local process started by scripts/e2e.sh."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
    p = browser.new_page()
    p.goto("http://127.0.0.1:3100")
    p.get_by_label("Local sign-in key").fill(json.loads(Path("accounts.json").read_text())["A"])
    p.get_by_text("Sign in →").click()
    p.get_by_text("Edit profile").click()
    p.get_by_label("Monthly cap").fill("275")
    p.get_by_text("Save pet").click()
    expect(p.get_by_text("$275.00 available")).to_be_visible()
    p.get_by_label("Note").fill("Pantry refill")
    p.get_by_label("Amount ($)").fill("48")
    p.get_by_text("Save task").click()
    expect(p.get_by_text("Pantry refill")).to_be_visible()
    p.get_by_text("Edit task").click()
    p.get_by_label("Note").fill("Pantry refill updated")
    p.get_by_text("Save changes").click()
    expect(p.get_by_text("Pantry refill updated")).to_be_visible()
    p.reload()
    p.get_by_text("Mark delivered").click()
    expect(p.get_by_text("$48.00 spent", exact=False)).to_be_visible()
    with p.expect_download() as result:
        p.get_by_text("Export JSON").click()
    record = json.loads(result.value.path().read_text())["records"][0]
    assert record["done"] and record["cents"] == 4800
    p.set_viewport_size({"width": 375, "height": 800})
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    browser.close()
    print("PASS sign-in, save, reload, delivery, export and mobile width")
