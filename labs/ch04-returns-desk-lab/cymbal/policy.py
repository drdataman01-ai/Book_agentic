"""Cymbal's return policy and a small index over it (owner: Finance).

Step 8 cites the section and version that this index returns. A real
index would use embeddings and be refreshed from Finance's documents
(Chapter 5 builds one); a word-overlap ranking is enough for five sections.
"""
import re

VERSION = "2026.3"

SECTIONS = {
    "1": ("Return window", "Items can be returned within 90 days of delivery. "
          "Items delivered more than 90 days ago cannot be returned."),
    "2": ("Refund approval", "Refunds of up to $150 are approved automatically. "
          "Larger refunds are reviewed by a returns specialist within one business day."),
    "3": ("One refund per item", "Each item can be refunded once. If a return is "
          "already under way for an item, a second return cannot be started."),
    "4": ("Refund timing", "Refunds are paid to the original payment method once the "
          "return is approved and the warehouse has received the item, usually "
          "within 3 business days."),
    "5": ("Damaged deliveries", "Items that arrive damaged are handled by a support "
          "agent, who may send a replacement instead of a refund."),
}


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower())) - {"the", "a", "of", "is", "to", "and"}


def search(query: str, k: int = 3) -> list[dict]:
    """The k sections that share the most words with the query."""
    scored = sorted(SECTIONS.items(), key=lambda kv: -len(
        _words(query) & _words(kv[1][0] + " " + kv[1][1])))
    return [{"section": n, "title": t, "text": body, "version": VERSION}
            for n, (t, body) in scored[:k]]
