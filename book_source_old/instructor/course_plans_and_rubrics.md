# Course Plans and Rubrics

*For instructors using* Designing Agentic AI Solutions. *Chapter, section and appendix numbers on this page refer to the book.*

The book supports one-semester courses, and shorter courses of seven or
eight weeks, for graduate and upper-level undergraduate students in
computer science, data science, information systems and business
analytics, and MBA technology electives. Instructors choose the **build
track** (design plus implementation and deployment), the **design
track** (no programming), or both, with mixed teams.

## A 14-week plan

*A 14-week course.*

| Week | Chapters                                                           | Work due                                    |
|:-----|:-------------------------------------------------------------------|:--------------------------------------------|
| 1    | 1 From building to designing; 2 The building blocks                | Appendix A setup; building-blocks exercises |
| 2    | 3 The designer’s toolkit                                           | Decomposition exercise and trade-off table  |
| 3    | 4 The business of AI solutions                                     | Value case exercise                         |
| 4    | 5 Support triage                                                   | Lab 5: MCP tool design and tests            |
| 5    | 6 Policy assistant                                                 | Lab 6: Cloud Run deployment                 |
| 6    | 7 Invoice to payment                                               | Lab 7: checkpoint                           |
| 7    | 8 Incident response                                                | Lab 8; capstone teams formed                |
| 8    | Midterm review; capstone proposals                                 | Capstone brief and process map              |
| 9    | 9 Fraud review                                                     | Lab 9: evaluation report                    |
| 10   | 10 Disruption rebooking                                            | Lab 10; capstone solution graphs            |
| 11   | 11 KYC and AML                                                     | Lab 11: controls evidence                   |
| 12   | 12 Forecasting, or 13 Loan memo (choose one; the other as reading) | Lab 12 or 13; capstone trade-offs           |
| 13   | 14 Running many agents; capstone project                                                        | Capstone build and evaluation               |
| 14   | Presentations                                                      | Memo, deployment, evaluation report         |

## A 10-week plan

Cover Chapters 1–4 in weeks 1–2; choose four cases (we suggest 5, 6, 7
and 9, which cover deployment, tool design, human-in-the-loop and
evaluation) for weeks 3–6; Chapter 14 in week 7; capstone work in weeks
8–9; presentations in week 10. Assign the remaining cases as reading
with their review questions.

## An 8-week plan

A short course, such as a half-semester module or an executive-education
program, should keep the whole design method and use fewer cases.
Chapters 1–4 are essential, because every case depends on them.
Chapters 5–7 come next: together they exercise each building block
once—retrieval in the policy assistant, MCP tool design in support
triage, and approval gates in invoice-to-payment—and all three start
from a published sample, which is easier in a short course than
designing from a blank page. The capstone becomes a smaller final
project (see the 8-week table below).

*An 8-week course.*

| Week | Chapters                                              | Work due                                           |
|:-----|:------------------------------------------------------|:---------------------------------------------------|
| 1    | 1 From building to designing; 2 The building blocks   | Appendix A setup; free-trial sign-up               |
| 2    | 3 The designer’s toolkit                              | Solution graph and trade-off table for returns     |
| 3    | 4 The business of AI solutions                        | Value case and one-page memo                       |
| 4    | 5 Support triage                                      | Lab 5: MCP tool design and tests                   |
| 5    | 6 Policy assistant                                    | Lab 6: Cloud Run deployment; project teams formed  |
| 6    | 7 Invoice to payment                                  | Lab 7: checkpoint; project proposal                |
| 7    | One elective case (9, 10 or 8), or project work       | Project solution graph and trade-off table         |
| 8    | Presentations; Chapter 14 rollout sections as reading | Memo, deployment (build track), evaluation summary |

### Choosing the elective in week 7
Pick the case that fits the audience. Chapter 9 (fraud review) suits
analytics and MBA students: asymmetric errors and evaluation. Chapter 10
(disruption rebooking) suits computer science students: handoffs between
agents and surge planning. Chapter 8 (incident response) suits an IT or
operations audience: event triggers and safe actions. Assign the other
two as reading with their review questions.

### The final project
Chapters 11–13 (KYC and AML, forecasting and replenishment, commercial
loan underwriting) form the project menu. Each team takes one as its
starting point, or brings a process from its own organization, and
produces the four deliverables of every case: a solution graph, a
trade-off table with a decision record, a one-page memo, and, on the
build track, a working deployment. Teams form in week 5 so they can work
on the project alongside Chapters 5 and 6.

### A 7-week variant
Drop week 7. Teams start the final project after Chapter 7 and present
in week 7; the elective cases become reading.

### Cloud credit
In a course this short, students sign up for the free trial in week 1;
the 90-day credit covers the whole course (Section A.2 of the book).

### Assessment
For the short course, a suggested weighting is labs 30%, case
assignments (Chapters 5–7) 30%, final project 30%, and participation in
design reviews 10%.

## Assessment

A suggested weighting: labs 30%, case assignments 25%, capstone 35%,
participation in design reviews 10%. Case assignments are the
end-of-chapter portfolio piece: solution graph, trade-off table,
deployment (build track) and memo.

## Rubrics

*Rubric for a case assignment or the capstone. Each criterion is scored
1–4.*

| Criterion (weight)            | 4: exemplary                                                                                                                               | 2: developing                                                                           | 1: missing                                           |
|:------------------------------|:-------------------------------------------------------------------------------------------------------------------------------------------|:----------------------------------------------------------------------------------------|:-----------------------------------------------------|
| Problem and baseline (10%)    | Process map with measured or well-sourced times, costs and error points; SUAO complete                                                     | Process described; numbers asserted without sources                                     | No baseline                                          |
| Solution graphs (20%)         | Two or more alternatives, well formed (W1–W8); every block choice justified                                                                | One design, or alternatives that differ trivially; some rule violations                 | Diagram without the notation or without alternatives |
| Trade-offs and decision (15%) | Constraints first; money rows; sensitivity; failure walk-through changes the design; decision record with reversal triggers                | Scores without reasons or sensitivity                                                   | Choice asserted                                      |
| Business case (20%)           | Floor case from measured inputs; the case’s key assumption identified and tested by the pilot plan; one-page memo the sponsor could act on | Value estimated but not separated into floor and upside; memo too long or too technical | No value case                                        |
| Build and deployment (15%)    | Deployed; tools follow T1–T9; identity and secrets handled; cleanup done                                                                   | Runs locally only, or tools API-shaped                                                  | Not built                                            |
| Evaluation (15%)              | Metrics tied to KPIs and risks; thresholds set in advance; adversarial and failure tests; results honestly reported                        | Some metrics, mostly answer quality                                                     | No evaluation                                        |
| Communication (5%)            | Clear, concise, plain language; graphs readable                                                                                            | Understandable with effort                                                              | Unclear                                              |

For the design track, replace “Build and deployment” with “Build plan”
(node cards for every agent, server and guardrail; deployment target
decision with reasons) and keep the other criteria.

## Running design reviews in class

Design reviews are the most valuable class activity this book supports.
A format that works: each team presents its solution graph for five
minutes; a second team, assigned in advance, plays the reviewer,
applying W1–W8, asking for the trade-off table, and choosing one node
for a failure walk-through on the spot; the instructor plays the sponsor
and asks the questions of Chapter 4: what changes, what is it worth,
what could go wrong, how will we know. Rotate roles weekly. Students
learn as much from reviewing as from presenting.

## The free design coach

The companion design coach—available as a Claude artifact and a custom
GPT—reviews a student’s solution graph (as a list of nodes and edges or
a picture) and trade-off table against the checklists in Appendix C of the book, and
points back to the relevant section of the book. It holds chapter
summaries and rubrics, not the book’s text, and it does not grade.
Instructors may require students to run their design through the coach
before a review, so that class time is spent on judgment rather than on
checklist items.
