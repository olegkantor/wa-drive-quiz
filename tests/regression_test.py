"""Regression tests: full browser flows with Playwright (Chromium).

Run:  python3 tests/regression_test.py
The results backend is mocked, so no real data is written.
"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
ADMIN, USER = "alekkantor@gmail.com", "spikekantor11@gmail.com"
KEY = "test-key-only"  # dummy key; the backend is mocked in these tests
LEVELS = ["easy", "medium", "hard", "situations"]
results = []


def check(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))


def mock(route, req):
    if req.method == "POST":
        body = {"ok": True}
        mock.saved.append(json.loads(req.post_data))
    else:
        ok = ("key=" + KEY) in req.url
        body = {"ok": ok, "rows": [dict(time="2026-12-29T10:00:00.000Z", user=s["user"], level=s["level"], score=s["score"], total=s["total"], passed=s["score"] == s["total"], answers=s["answers"]) for s in mock.saved]} if ok else {"ok": False}
    route.fulfill(status=200, body=json.dumps(body), headers={"content-type": "application/json", "access-control-allow-origin": "*"})
mock.saved = []


def new_page(b, w=390, h=844):
    pg = b.new_page(viewport={"width": w, "height": h})
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.route("https://script.google.com/**", mock)
    pg.goto(URL)
    # answer key for driving the quiz to 20/20 in tests
    pg.evaluate("""()=>{const src=[...document.scripts].pop().textContent;const pre=src.slice(src.indexOf('const BLUE'),src.indexOf('// Each item'));
      const B=eval(pre+';('+src.match(/const BANK=(\\{[\\s\\S]*?\\n\\]\\});/)[1]+')');window.__ANS={};for(const k in B)for(const x of B[k])window.__ANS[x.q]=x.a[0]}""")
    return pg


def login(pg, email):
    pg.fill("#email", email); pg.click(".go")


def play(pg, perfect=False, wrong=False):
    asked = []
    for _ in range(20):
        q = pg.text_content("#qtext"); asked.append(q)
        a = pg.evaluate("q=>__ANS[q]", q)
        if perfect:
            pg.locator(".opt", has_text=a).first.click()
        elif wrong:
            pg.locator(".opt").filter(has_not_text=a).first.click()
        else:
            pg.click(".opt >> nth=0")
        pg.click("#nextBtn")
    return asked


with sync_playwright() as p:
    b = p.chromium.launch()

    # --- login gate
    pg = new_page(b)
    login(pg, "nobody@example.com")
    check("login: unknown email rejected", "not on the access list" in pg.text_content("#loginErr") and not pg.is_visible("#app"))
    login(pg, "SpikeKantor11@Gmail.com ")
    check("login: allowed email accepted, case-insensitive", pg.is_visible("#app"))
    check("login: user sees no Admin button", not pg.is_visible("#adminBtn"))
    pg.click("#loginBtn")
    check("logout: returns to sign-in", pg.is_visible("#gate") and not pg.is_visible("#app"))
    pg.close()

    # --- every level: full session, scoring, saving, diagrams
    for lvl in LEVELS:
        mock.saved.clear()
        pg = new_page(b); login(pg, USER); pg.click(f'.lv[data-l={lvl}]')
        check(f"{lvl}: tag shows level", pg.text_content("#qtag") == lvl.upper())
        figs = 0; asked = []
        for i in range(20):
            figs += pg.is_visible("#qfig"); asked.append(pg.text_content("#qtext"))
            pg.click(".opt >> nth=0")
            check(f"{lvl}: feedback shown q{i+1}", pg.is_visible("#fb")) if i == 0 else None
            pg.click("#nextBtn")
        check(f"{lvl}: 20 different questions in a session", len(set(asked)) == 20)
        check(f"{lvl}: result screen after 20", pg.is_visible("#result") and "/ 20" in pg.text_content(".verdict .big"))
        pg.wait_for_timeout(200)
        check(f"{lvl}: result saved with 20 answers", mock.saved and len(mock.saved[-1]["answers"]) == 20 and mock.saved[-1]["level"] == lvl)
        if lvl == "situations":
            check("situations: every question shows a diagram", figs == 20, figs)
        if lvl in ("easy", "medium"):
            check(f"{lvl}: no diagrams", figs == 0, figs)
        check(f"{lvl}: no horizontal overflow at 390px", pg.evaluate("document.documentElement.scrollWidth") <= 390)
        check(f"{lvl}: no script errors", not pg.errs, pg.errs)
        pg.close()

    # --- retake Situations many times (the reported bug)
    pg = new_page(b); login(pg, USER); pg.click(".lv[data-l=situations]")
    sessions = []
    sessions.append(play(pg, perfect=True))
    btns = pg.eval_on_selector_all("#result button", "e=>e.map(x=>x.textContent)")
    check("situations pass: Retake button offered", any("Retake Situations" in t for t in btns), btns)
    check("situations pass: no 'Next level' jump to another level", not any("Next level" in t for t in btns), btns)
    check("situations pass: verdict PASS", "PASS" in pg.text_content(".verdict"))
    for n in range(2, 11):
        pg.click("#againBtn")
        check(f"situations retake #{n}: back to question 1 of Situations", pg.text_content("#qnum") == "Question 1 of 20" and pg.text_content("#qtag") == "SITUATIONS" and pg.text_content("#score") == "Correct: 0")
        sessions.append(play(pg, perfect=(n % 2 == 0), wrong=(n % 2 == 1)))
    allq = [q for s in sessions for q in s]
    check("situations: 10 retakes cover all 200 cases with no repeats", len(set(allq)) == 200 and len(allq) == 200, len(set(allq)))
    pg.click("#againBtn"); s11 = play(pg)
    check("situations: retake #11 still works after the pool is used up", len(set(s11)) == 20)
    check("situations: failed run also offers Retake", "Retake Situations" in pg.text_content("#againBtn"))
    pg.click("#restartBtn")
    check("header Restart after finishing returns to a new session", pg.is_visible("#quiz") and pg.text_content("#qnum") == "Question 1 of 20")
    check("retakes: no script errors", not pg.errs, pg.errs)
    pg.close()

    # --- restart mid-quiz
    pg = new_page(b); login(pg, USER); pg.click(".lv[data-l=situations]")
    for _ in range(5): pg.click(".opt >> nth=0"); pg.click("#nextBtn")
    pg.click("#restartBtn")
    check("restart mid-quiz resets to question 1 and score 0", pg.text_content("#qnum") == "Question 1 of 20" and pg.text_content("#score") == "Correct: 0")
    pg.close()

    # --- next-level chain on a pass
    for lvl, nxt in [("easy", "Medium"), ("medium", "Hard"), ("hard", "Situations")]:
        pg = new_page(b); login(pg, USER); pg.click(f".lv[data-l={lvl}]"); play(pg, perfect=True)
        btns = pg.eval_on_selector_all("#result button", "e=>e.map(x=>x.textContent)")
        check(f"{lvl} pass: offers Retake and 'Next level: {nxt}'", any("Retake" in t for t in btns) and any(nxt in t for t in btns), btns)
        pg.click("#upBtn")
        check(f"{lvl} -> {nxt}: next level starts", pg.text_content("#qtag") == nxt.upper())
        pg.close()

    # --- fail shows only Retake, and missed list
    pg = new_page(b); login(pg, USER); pg.click(".lv[data-l=hard]"); play(pg, wrong=True)
    btns = pg.eval_on_selector_all("#result button", "e=>e.map(x=>x.textContent)")
    check("fail: FAIL verdict, 20 missed listed", "FAIL" in pg.text_content(".verdict") and pg.locator(".mi").count() == 20)
    check("fail: no Next level button", not any("Next level" in t for t in btns), btns)
    pg.close()

    # --- admin
    mock.saved.clear()
    pg = new_page(b); login(pg, ADMIN)
    check("admin: Admin button visible", pg.is_visible("#adminBtn"))
    pg.click(".lv[data-l=situations]"); play(pg); pg.wait_for_timeout(200)
    pg.click("#adminBtn"); pg.fill("#akey", "wrong"); pg.click("#aload"); pg.wait_for_timeout(200)
    check("admin: wrong key rejected", "Wrong admin key" in pg.text_content("#astat"))
    pg.fill("#akey", KEY); pg.click("#aload"); pg.wait_for_timeout(200)
    check("admin: history loads", "1 sessions" in pg.text_content("#astat"))
    pg.click(".sess summary")
    check("admin: session expands to 20 answers", pg.locator(".sess .ans > div").count() == 20)
    pg.click("#aback")
    check("admin: back to quiz", pg.is_visible("#quiz"))
    pg.close()

    # --- desktop layout
    pg = new_page(b, 1280, 800); login(pg, USER); pg.click(".lv[data-l=situations]")
    check("desktop: diagram visible and no overflow", pg.is_visible("#qfig") and pg.evaluate("document.documentElement.scrollWidth") <= 1280)
    pg.close()
    b.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
