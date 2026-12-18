# Designing Agentic AI Solutions: chapter structure (as of 17 Dec 2026)

Part II is now "Ten Business Cases" (Chapters 4 to 13).

| Ch | Case | Lab folder | Label |
|---|---|---|---|
| 4 | Cymbal returns desk (build) | ch04-returns-desk-lab | ch:case-support |
| 5 | Policy assistant | ch05-policy-assistant-lab | ch:case-policy |
| 6 | Invoice to payment | ch06-invoice-checkpoint-lab | ch:case-invoice |
| 7 | IT incident response | ch07-incident-triage-lab | ch:case-incident |
| 8 | Credit card fraud review | ch08-fraud-review-lab | ch:case-fraud |
| 9 | Airline disruption rebooking | ch09-storm-rebooking-lab | ch:case-airline |
| 10 | **Hospital coding with an auditable record (Larkspur Health)** | ch10-coding-audit-lab | ch:case-coding |
| 11 | KYC and AML onboarding (was 10) | ch11-kyc-controls-lab | ch:case-kyc |
| 12 | Demand forecasting (was 11) | ch12-greenleaf-forecast-lab | ch:case-forecast |
| 13 | Running many agents, capstone (was 12) | ch13-order-desk-lab | ch:capstone |

## Decisions
- Chapter 10 is the book's reference audit trail: input tables (frozen chart snapshot) and output tables (one row per proposed code), in BigQuery, with a run manifest, row hashes, and seven controls written as SQL. Chapter 11 (KYC) supplies the second half: the hash-chained action log.
- Earlier chapters' audit-trail mentions (Ch 1, 3, 6) now point to Chapter 10; Ch 3's responsibility table lists both 10 and 11.
- Industry choice for the new case: hospital inpatient coding (not insurance, not EU, not a third banking case).
- Lab 10 runs locally on DuckDB with the same BigQuery SQL (translated by sqlglot), or in BigQuery with LARKSPUR_WAREHOUSE=bigquery. Only the tamper test needs DML, so the BigQuery sandbox runs everything else.
- Appendix A's lab table was rebuilt to match chapter numbers (it was offset by one before).
- 17 Dec 2026: the author decided to keep all ten cases rather than drop a chapter to hold the page count (Chapter 10 added about 18 pages).
- To offset it, Chapter 5 was trimmed from 24 to 17 pages (prose condensed; the process-map, three-designs, evaluation-set and go/no-go tables and the decision record folded into prose; all listings kept), and Chapter 11's audit-trail subsection was cut to the hash chain plus a pointer to Chapter 10. The book is 284 pages, about 10 more than before Chapter 10.
- Chapter 5 now numbers its tables 5.1 to 5.7 and listings 5.1 to 5.6; Chapter 11's controls matrix is Table 11.7. The policy and KYC labs' references were updated to match.
- Infographics regenerated with infographic/src/make.py: new page for Chapter 10 (q_chapter_coding); KYC, forecasting and capstone pages renumbered to 11 to 13; Chapter 5's table references updated.
- Chapter 6 trimmed from 17 to 14 pages (process table folded into prose; prose condensed; all listings and the review-policy, design, trade-off and threshold tables kept). Its tables are now 6.1 to 6.6; the invoice lab and infographic06 were updated. The book is 281 pages, about 7 more than before Chapter 10.
- Infographic audit (17 Dec): every page's table and listing references were checked against the build. The Chapter 4 page was rewritten because it described an older chapter (a support-triage design comparison) rather than "Building Cymbal's Returns Desk", and it now cites Table 4.1, Table 4.2 and Listings 4.1–4.33. The Chapter 3 page now cites Tables 3.9 and 3.12 and points the trace-ID trail to Chapters 10 and 11. The Chapter 9 page cites Listing 9.3 for compensation. All other pages were correct.
- Lab folders renamed with a two-digit chapter prefix (ch04- to ch13-). Appendix A's lab table (tab:trial-labs) now has a Folder column; the book is 282 pages.
