# Chapter infographics

Each chapter's one-page infographic is generated from `make.py` (content) and
`style.css` (design), then printed to a letter-size PDF by `render.py`.

    python3 make.py      # writes html/infographic01.html ... infographic14.html
    python3 render.py    # writes pdf/infographic01.pdf ... infographic14.pdf

`render.py` uses Playwright with Google Chrome and reports any page whose content
does not fit. Copy the PDFs from `pdf/` into the book's `infographic/` folder.
