import os
from collections import Counter
from pathlib import Path
import re
from urllib.parse import unquote, urlparse

from playwright.sync_api import expect, sync_playwright

WORK = Path(__file__).resolve().parents[1]
MATH = WORK / "node_modules/mathjax/es5"
CHROME = Path(os.environ.get("ANKI_ZMD_CHROMIUM", "C:/Program Files/Google/Chrome/Application/chrome.exe"))
ORIGIN = "https://anki-media.test"
CORE = "_english-zmd.js"
MERMAID = "_english-zmd-mermaid.js"
FIRST = "_english-zmd-comprehensive.md"
SECOND = "_english-zmd-second.md"
MISSING = "_english-zmd-missing.md"
STYLE = (WORK / "renderer/supplement.css").read_text(encoding="utf-8")
BOOTSTRAP = (WORK / "renderer/answer.html").read_text(encoding="utf-8")
NATIVE = r"""<script>
window.MathJax = {
    tex: { processEscapes: false, processEnvironments: false, processRefs: false,
           packages: {'[+]':['noerrors','mathtools'],'[-]':['textmacros']} },
    loader: {load:['[tex]/noerrors','[tex]/mathtools'],
             paths:{mathjax:'/mathjax'}},
    startup: {typeset: false}
};
</script>
<script src="/mathjax/tex-chtml-full.js"></script>"""


def card(source):
    content = BOOTSTRAP.replace("{{#Extra description}}", "").replace("{{/Extra description}}", "")
    return content.replace("{{Extra description}}", source)


def replace_card(page, rendered):
    page.evaluate("""async html => {
        const qa = document.querySelector('#qa');
        qa.innerHTML = html;
        for (const original of qa.querySelectorAll('script')) {
            const script = document.createElement('script');
            script.textContent = original.textContent;
            original.replaceWith(script);
        }
    }""", '<p class="card-outside">Unchanged original card content</p>' + rendered)


def test_http(browser):
    counts = Counter()
    off_origin = []
    errors = []
    page = browser.new_page(viewport={"width": 390, "height": 750}, is_mobile=True, has_touch=True)
    page.on("pageerror", lambda error: errors.append(str(error)))
    source = (WORK / "fixtures/browser.html").read_text(encoding="utf-8")
    field = re.search(r'<template data-english-zmd-source>([\s\S]*?)</template>', source)[1]
    # Preserve a code-block directive and confirm that it remains literal.
    field += "\n\n~~~text\n[Markdown: _must-not-load.md]\n~~~\n\n"
    field += f"<div>{chr(96)}inline &lt;br&gt; and <int>{chr(96)}</div>"
    field += '<div><br></div><div>~~~cpp</div><div>std::vector<int> items;</div><div>~~~</div>'
    field += '<div><br></div><div>~~~math title</div><div>\\( literal \\)</div><div>~~~</div>'
    field += '\n\n<pre><code>\n[Markdown: _never-load.md]\n</code></pre>\n'
    document = (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                f'<style>{STYLE}</style>{NATIVE}<div id="qa" class="card">'
                '<p class="card-outside">Unchanged original card content</p>' + card(field) + "</div>")

    def respond(route):
        url = route.request.url
        if not url.startswith(ORIGIN + "/"):
            off_origin.append(url)
            route.abort()
            return
        name = unquote(urlparse(url).path.lstrip("/"))
        counts[name] += 1
        if name == "review":
            route.fulfill(body=document, content_type="text/html; charset=utf-8")
        elif name.startswith("mathjax/"):
            route.fulfill(path=MATH / name.removeprefix("mathjax/"))
        elif (WORK / "runtime" / name).is_file():
            route.fulfill(path=WORK / "runtime" / name)
        elif (WORK / "fixtures" / name).is_file():
            route.fulfill(path=WORK / "fixtures" / name)
        elif name == MISSING and counts[MISSING] > 1:
            route.fulfill(body="# Back after retry", content_type="text/plain")
        else:
            route.fulfill(status=404, body="Missing test file")

    page.route("**/*", respond)
    page.goto(ORIGIN + "/review")
    root = page.locator(".english-zmd")
    expect(root.locator("strong").first).to_have_text("bold")
    expect(root.locator("mjx-container")).to_have_count(1)
    expect(root.locator(".english-zmd-error").first).to_contain_text(MISSING)
    expect(root.locator("details[open]")).to_have_count(0)
    assert not any(counts[name] for name in (FIRST, SECOND, MERMAID, "_must-not-load.md", "_never-load.md"))
    expect(root.locator("pre code").first).to_contain_text("[Markdown: _must-not-load.md]")
    expect(root.locator("pre code").last).to_contain_text("[Markdown: _never-load.md]")
    expect(root.locator("code").get_by_text("inline <br> and <int>")).to_be_visible()
    expect(root.locator("pre code.language-cpp")).to_have_text("std::vector<int> items;\n")
    expect(root.locator("pre code.language-tex")).to_contain_text(r"\( literal \)")
    expect(root.locator(".english-zmd-part").nth(3)).to_contain_text("After both.")
    root.get_by_role("button", name="Retry").click()
    expect(root.get_by_role("heading", name="Back after retry")).to_be_visible()
    assert counts[MISSING] == 2
    print("PASS inline, code protection, mixed order, useful missing-file diagnostic and retry")

    first = root.locator("details").nth(0)
    second = root.locator("details").nth(1)
    collapsed = root.locator("details").nth(2)
    first.locator("summary").click()
    expect(first.get_by_role("heading", name="Markdown reference fixture")).to_be_visible()
    expect(first.locator("mjx-container")).to_have_count(6)
    expect(first.locator(".english-zmd-diagram svg")).to_have_count(2, timeout=25000)
    expect(first.locator(".english-zmd-diagram svg style")).to_have_count(2)
    expect(first.locator("input[type=checkbox]")).to_have_count(2)
    expect(first.locator("table")).to_have_count(1)
    expect(first.locator("pre code.language-cpp .hljs-keyword").first).to_be_visible()
    expect(first.locator("pre code.language-python .hljs-keyword").first).to_be_visible()
    expect(first.locator("code").first).to_have_text(r"\( this is literal \)")
    assert first.locator("mjx-merror").count() == 0
    assert "\\ce" not in first.locator("mjx-container").nth(4).inner_text()
    expect(first.locator(".fixture-accent")).to_have_attribute("dir", "rtl")
    expect(first.locator(".fixture-accent")).to_have_css("color", "rgb(33, 102, 145)")
    expect(first.get_by_text("Inline CSS sample")).to_have_css("text-decoration-line", "underline")
    expect(page.locator("#qa > .card-outside")).not_to_have_css("color", "rgb(1, 2, 3)")
    expect(first.locator(".card-outside")).to_have_css("color", "rgb(1, 2, 3)")
    assert first.locator("img").evaluate("(image) => image.complete && image.naturalWidth > 0")
    assert first.locator("a[href^='#']").count() == 1
    assert first.locator("summary").evaluate("(button) => getComputedStyle(button).borderTopWidth") != "0px"
    assert first.locator(".english-zmd-content").evaluate("(body) => getComputedStyle(body).borderTopWidth") == "0px"
    assert counts[FIRST] == 1 and counts[MERMAID] == 1 and counts[SECOND] == 0
    print("PASS CommonMark/GFM, bidirectional content, scoped CSS, code, local image, MathJax/mhchem and both Mermaid diagrams")

    second.locator("summary").click()
    expect(second.get_by_role("heading", name="Second attachment")).to_be_visible()
    first.locator("summary").click()
    expect(first.get_by_role("heading", name="Markdown reference fixture")).to_be_hidden()
    expect(second.get_by_role("heading", name="Second attachment")).to_be_visible()
    first.locator("summary").click()
    expect(first.locator(".english-zmd-diagram svg").first).to_be_visible()
    collapsed.locator("summary").click()
    expect(collapsed.get_by_role("heading", name="Hidden heading")).to_be_visible()
    expect(collapsed.get_by_text("bold", exact=True)).to_be_visible()
    assert counts[FIRST] == counts[SECOND] == counts[MERMAID] == counts[CORE] == 1
    page.locator("#qa").evaluate("(node) => node.classList.add('nightMode')")
    expect(root.locator("summary").first).to_have_css("background-color", "rgb(40, 40, 40)")
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    print("PASS independent controls, cached reopening, inline details, dark mode and mobile width")

    replace_card(page, "")
    expect(root).to_have_count(0)
    replace_card(page, card("<div><br></div>"))
    expect(root).to_have_count(0)
    replace_card(page, card('[Markdown:' + SECOND + ']\n\n<script>window.unsafeExecuted=1</script>\n\n'
                           '<img src="https://outside.test/test.png" onerror="window.unsafeExecuted=2">\n'
                           '<a href="javascript:alert(1)">unsafe link</a>'))
    expect(root.get_by_role("heading", name="Second attachment")).to_be_visible()
    expect(root.locator("summary")).to_have_count(0)
    expect(root.locator(".english-zmd-label")).to_have_text(re.compile(SECOND))
    expect(root.locator("mjx-container")).to_have_count(1)
    assert not page.evaluate("window.unsafeExecuted")
    assert not root.locator("a").get_attribute("href")
    assert counts[CORE] == counts[MERMAID] == 1 and counts[SECOND] == 2
    assert not off_origin, off_origin
    assert not errors, errors
    print("PASS empty field, in-place file label, inert HTML, successive reviews and no off-origin resources")
    page.close()


def test_file(browser):
    import shutil
    import tempfile

    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        directory = Path(directory)
        for name in (CORE,):
            shutil.copyfile(WORK / "runtime" / name, directory / name)
        shutil.copyfile(WORK / "fixtures" / SECOND, directory / SECOND)
        page_file = directory / "test.html"
        page_file.write_text('<meta charset="utf-8">' + card('[Markdown:' + SECOND + ']'), encoding="utf-8")
        page = browser.new_page()
        page.goto(page_file.as_uri())
        expect(page.get_by_role("heading", name="Second attachment")).to_be_visible()
        page.close()
    print("PASS file:// XHR in Chromium with local-file access enabled")


if __name__ == "__main__":
    assert (WORK / "runtime" / CORE).is_file(), "Offline renderer bundle is missing"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=CHROME if CHROME.is_file() else None,
            args=["--allow-file-access-from-files"],
            headless=True,
        )
        print("Chromium", browser.version)
        test_http(browser)
        test_file(browser)
        browser.close()

