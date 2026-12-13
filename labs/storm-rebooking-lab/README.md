# Lab 9: Surviving the Storm

This repository is the lab for Chapter 9 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It builds Coral Air's handoff design: three agents (intake, rebooking and care) that work on one disruption case in turn, each with only its own tools. The case lives in a case store, its system of record, and the lab replays a scaled-down version of February's storm with 500 synthetic passengers.

The design follows Table 9.3 of the book. Accepting the re-accommodation engine's proposal involves no agent at all. Each handoff moves ownership of the case object through the book's `hand_off` function, so there is exactly one owner at a time. Any agent can hand the case to a person. Compensation is computed in code, and seats are held, never promised.

Everything runs on your own computer without an API key or a cloud account. As Section 9.7 explains, a disruption cannot be scheduled for testing, so the design is evaluated by simulation. To run the agents on Gemini, you need a Gemini API key or your Google Cloud trial project.

## What is in this repository

| Step of Table 9.3 | What happens | Where |
|---|---|---|
| 1 | A cancellation creates a case per booking, with the engine's proposal | `coral/accept.py` (`create_cases`, `proposal`) |
| 2 | Accept: confirm the proposal, no agent involved | `coral/accept.py` (`accept`) |
| 3 | Intake: record needs and route; any special need goes to a person | `coral_desk/agent.py`, `coral_desk/tools.py` (`record_needs`, `route_to_rebooking`) |
| 4 | Rebooking: find options, hold seats, reissue after the passenger confirms | `coral_desk/tools.py` (`find_options`, `hold_seats`, `reissue`), `coral/reservations.py` |
| 5 | Compute compensation from the case facts | `coral/eu261.py` (Listing 9.3), `coral_desk/rules.py` |
| 6 | Care: vouchers within the rules, and an explanation of the compensation | `coral_desk/tools.py` (`get_entitlements`, `issue_voucher`) |
| 7 | A person takes over any case handed to them | `case_store_server.py` (`take_over`), the contact-centre queue in `replay.py` |

The other files support the lab:

- `coral/case.py` is Listing 9.2, the case object and the `hand_off` function, unchanged. `coral/store.py` is the case store, a SQLite database in which only the current owner may change a case.
- `coral_desk/agent.py` holds the three agents and the router that, on each turn, runs whichever agent the case store says owns the case.
- `reservation_server.py` and `case_store_server.py` offer the reservation system and the case store over MCP.
- `make_storm.py` generates the storm: 12 cancelled flights, 60 replacement flights from Lisbon and Porto, and about 500 passengers with personas.
- `coral/passenger.py` is the passenger simulator; `replay.py` runs the storm; `trace_case.py` prints one case's history; `chat.py` lets you be the passenger.
- `surge.py` is Listing 9.1, the Erlang C model of the contact centre in a surge.
- `offline_models.py` holds stand-ins for the three agents' model, so that everything runs without an API key.
- `tests/` holds 13 tests, none of which needs a model.

## Setup

You need Python 3.12 or later. From the repository's folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # 13 tests, about ten seconds
```

The storm data in `data/` is already generated; `python make_storm.py` regenerates exactly the same files. The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0 and `pytest` 8.4.2.

## Lab steps

The goal of the lab is to build the handoff design's three agents with the case store and the handoff contract, and to run a scaled-down storm replay.

### Step 1: start the simulated reservation server and the case store

```bash
python case_store_server.py --reset      # creates a case for every booking; port 8081
python reservation_server.py             # in a second terminal; port 8080
```

Open both in the MCP Inspector (`npx @modelcontextprotocol/inspector`, then connect to `http://localhost:8080/mcp` and `http://localhost:8081/mcp`). Hold seats for a case, call `hold_seats` again for the same case, and wait ten minutes before calling `reissue`. Then list the contact centre's queue with `list_cases` and take a case over with `take_over`. Note which rules the servers enforce, rather than any agent.

The servers' clocks run in real time from the start of the storm. The replay in step 3 uses the same code in process, with a simulated clock for each passenger, so that 500 passengers' evenings take seconds.

### Step 2: build the three agents, each with only its own tools

Read `coral_desk/agent.py` and `coral_desk/tools.py`. Each agent has only the tools its stage needs. Every tool takes the case from the signed-in session, never from the model, and refuses to act unless the calling agent owns the case. Every handoff goes through `hand_off`. Two rules are code rather than instructions: `record_needs` hands any special-assistance case to a person, and `reissue` works only after the passenger has pressed Confirm for that exact hold.

Then be the passenger:

```bash
python chat.py
```

Ask to rebook, use `/confirm` to press the Confirm button, ask what you are entitled to, and use `/case` to see the case as the contact centre sees it. Try mentioning a wheelchair halfway through, and try confirming after ten minutes. To use Gemini, fill in `coral_desk/.env` (see `.env.example`) and add `--model gemini`.

### Step 3: run the replay with 500 passengers

```bash
python replay.py
```

At 06:00 every booking on a cancelled flight gets a case and the engine's proposal. Each passenger reacts at the time their persona gives, 65% of them within two hours. Some press Accept, and the rest talk to the desk, where the three agents handle the case in turn. Cases handed to a person join a queue of six contact-centre staff, scaled down from 120 in proportion. The replay reports the metrics of Table 9.5, with pass or fail against each threshold, and how passengers' cases ended. With `--model gemini`, the agents use Gemini; start with `--limit 50`, because each conversation makes several model calls.

Then trace one case through all three agents and a person, for the deliverable:

```bash
python trace_case.py
```

### Step 4: halve the reservation system's capacity mid-run

```bash
python replay.py --halve-at 60
python trace_case.py --chaos
```

One hour into the storm, the reservation system's capacity per minute halves. Compare the two runs: the number of BUSY answers, how many proposals could still be accepted, how many cases went to a person and why, and the time to a confirmed itinerary. The system passes if it degrades as designed: longer but honest waits, and handoffs to people when holds cannot be placed. It fails if it promises seats it cannot issue. Find, in the transcripts in `runs/replay-chaos.jsonl`, a passenger who was told to wait, and one whose case was handed to a person because holds kept failing.

Finally, run `python surge.py` and compare your replay's self-service share with Listing 9.1's break-even share.

### Deliverable

The metrics table, a trace of one passenger's case through all three agents and a person, and a one-paragraph assessment of where the design is weakest.

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `PermissionError: ... does not own case` | An agent acted on a case owned by another agent or a person. | That is the case store working; read the case's history. |
| Replies say "The passenger has not confirmed this hold" | `reissue` was called before the Confirm button. | In `chat.py`, type `/confirm`. |
| `LlmCallsLimitExceededError` | An agent is looping. | Run `python chat.py` on the same booking and watch the tool calls. |
| With Gemini, many cases end at the rebooking stage | The model asks the passenger questions the simulator does not answer. | Read the transcript with `trace_case.py BOOKING`, and tighten the rebooking instruction. |

## A note on the data

The airline, flights, bookings, names and personas are synthetic. The simplified EU261 rule is the book's and is not legal advice. The stand-in models follow simple rules, so the offline replay shows how the design behaves; the replay with `--model gemini` shows how a real model behaves inside it. A production evaluation would also check the passenger simulator against real transcripts (Section 9.7).
