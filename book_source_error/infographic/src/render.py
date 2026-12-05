"""Render html/infographicNN.html to pdf/infographicNN.pdf (one letter page each)
and report any page whose content does not fit."""
import glob, os, sys
from playwright.sync_api import sync_playwright

here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(here, "pdf"), exist_ok=True)
only = sys.argv[1:]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 816, "height": 1056})
    for f in sorted(glob.glob(os.path.join(here, "html", "infographic*.html"))):
        name = os.path.basename(f)[:-5]
        if only and name not in only:
            continue
        pg.goto("file://" + f)
        pg.wait_for_timeout(150)
        over = pg.evaluate("""() => { const m = document.querySelector('main');
            const kids = [...m.children]; const last = kids[kids.length-1].getBoundingClientRect().bottom;
            return {main: m.scrollHeight - m.clientHeight, page: document.querySelector('.page').scrollHeight - 1056,
                    slack: Math.round(m.getBoundingClientRect().bottom - last)}; }""")
        pg.pdf(path=os.path.join(here, "pdf", name + ".pdf"), width="8.5in", height="11in", print_background=True,
               margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        pg.screenshot(path=os.path.join(here, "pdf", name + ".png"), full_page=False)
        print(f"{name}: overflow main={over['main']}px page={over['page']}px, space left at bottom={over['slack']}px")
    b.close()
