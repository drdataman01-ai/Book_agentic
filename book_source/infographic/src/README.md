# Chapter infographics

Each chapter's one-page infographic is generated from `make.py` (content) and
`style.css` (design), then printed to a letter-size PDF by `render.py`.

    python3 make.py      # writes html/infographic01.html ... infographic13.html
    python3 render.py    # writes pdf/infographic01.pdf ... infographic13.pdf

`render.py` uses Playwright with Google Chrome and reports any page whose content
does not fit. Copy the PDFs from `pdf/` into the book's `infographic/` folder.

Since December 2026 every chapter page is built question by question: one card per
chapter question, each naming the tool the chapter teaches and showing a compact
version of the chapter's own tables as examples. The page functions are
`q_chapter1` ... `q_chapter14`, `q_chapter_coding` (Chapter 10) (and `chapter4`, which now renders as Chapter 3; the old Chapter 3 page is no longer generated) near the end of `make.py`; the
older `CASES` entries are kept for reference but are overridden. `render.py`
scales each page's content to fill the sheet and prints the zoom it used.
