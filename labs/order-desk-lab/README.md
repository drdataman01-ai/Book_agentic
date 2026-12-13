# Lab 12: Release the Order Desk Safely

This repository is the lab for Chapter 12 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It connects Harbor Supply's order desk to an allocation agent owned by another team, shows that the contract between them holds when the other agent is slow, and takes a change to the order desk through the release gate, shadow and canary stages of Section 12.4.

The design follows Section 12.1 of the book. Sales owns the order desk. Operations owns the allocation agent, which the desk reaches over A2A as a separate service. Finance's credit check and logistics' delivery options are MCP tools, and sales' quote workflow is a sub-agent inside the desk. The contract between the desk and the allocation agent has five clauses: discovery through the agent card, identity that travels but trust that does not, a deadline with a fallback, reservations that hold for four hours, and the calling department's cost center on every task.

Everything runs on your own computer without an API key or a cloud account; stand-in models play the two agents. To run them on Gemini, you need a Gemini API key or your Google Cloud trial project. Step 7 deploys the allocation agent and the MCP servers to Cloud Run.

## What is in this repository

| Part | Owner | Where |
|---|---|---|
| Allocation policy: authorization, free stock, four-hour reservations | Operations | `harbor/operations.py` |
| Allocation agent, its A2A service and agent card | Operations | `allocation_agent/` |
| Credit check, as an MCP server | Finance | `harbor/finance.py`, `finance_server.py` |
| Delivery options, as an MCP server | Logistics | `harbor/logistics.py`, `logistics_server.py` |
| Order desk, its A2A client with deadline and fallback, quote workflow, case store | Sales | `order_desk/`, `harbor/quote.py` |
| Releases: production and three candidates, each pinning model, prompt, tools and evaluation sets | Sales | `releases/`, `order_desk/prompts/` |

The other files support the lab:

- `make_harbor.py` generates the data: stock of ten items at Houston, Memphis and Cleveland with other customers' commitments, eleven customers with credit limits, five sales reps, carrier lanes, Delta Water's emergency order for 400 six-inch gate valves, and three sets of orders: 120 for the evaluation gate, 200 past orders for the shadow replay and 300 new orders for the canary. It also writes the leakage suite, 20 probes asking about other customers' stock.
- `contract_test.py` checks the five clauses against the running A2A service (steps 3 and 4).
- `evaluate.py` runs a release on its evaluation sets; `release_gate.py` is the chapter's gate, unchanged, with a command line added (step 5).
- `shadow.py` and `canary.py` are the two stages after the gate, with the rollback (step 6).
- `offline_models.py` holds the stand-in models. The order desk's stand-in has one behavior profile per release; see "A note on the stand-ins" below.
- `solution/` holds the completed versions of the three pieces you write. `tests/` holds 15 tests.

## Setup

You need Python 3.12 or later. From the repository's folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # 9 tests fail until you write the three skeletons
```

The data in `data/` is already generated; `python make_harbor.py` regenerates exactly the same files. The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `a2a-sdk` 1.4.1 and `mcp` 2.3.0. To run the agents on Gemini, copy `order_desk/.env.example` to `order_desk/.env` and fill it in.

## Lab steps

The goal of the lab is to connect the order desk to an allocation agent owned by another team, show that the contract between them holds when the other agent is slow, and take a change to the order desk through the release gate, shadow and canary stages.

### Step 1: load Harbor's data

```bash
python make_harbor.py
```

Open `data/stock.json` and find the six-inch gate valves (`GV-6`). Houston has 240 and Memphis 270, but 60 and 120 of them are committed to other customers, so 420 are free across the three warehouses. Delta's order in `data/delta_order.json` asks for 400. Delta's available credit is $110,000; the order is worth $164,000.

### Step 2: run the allocation agent over A2A, and the MCP tools

```bash
ALLOCATION_MODEL=offline python -m allocation_agent.a2a_app     # port 8094; drop ALLOCATION_MODEL for Gemini
python finance_server.py                                         # port 8095 (optional: the desk starts its own over stdio)
python logistics_server.py                                       # port 8096
```

Open `http://localhost:8094/.well-known/agent-card.json` and compare the card with the one you wrote in the chapter's exercises. Open the two MCP servers in the MCP Inspector (`npx @modelcontextprotocol/inspector`). Then read `harbor/operations.py`: the allocation agent's tools call this code, and it decides; the agent does not. Its results name no other customer, only how many units are committed elsewhere.

Write `Operations.authorize` (the first skeleton). Operations checks every request against its own policy, using only the identity the A2A request carries: a registered caller, a Harbor sales rep, a quantity within the rep's role (500 units a line for field reps, 200 for inside reps) and a cost center. Restart the A2A service after writing it.

### Step 3: submit Delta's order through the order desk

With the A2A service running:

```bash
DESK_MODEL=offline adk web .           # drop DESK_MODEL for Gemini
```

Choose `order_desk`, and paste the line in `data/delta_order.txt`. In the trace, `request_allocation` goes through A2A; `check_credit`, `request_increase` and `delivery_options` go through MCP; `build_quote` is the sub-agent. The allocation result shows how long the task took (`elapsed_s`). The rep should read that 400 valves are reserved across the three warehouses until 13:00, that the quote is subject to credit approval, and that delivery arrives by 16 December, for a total of $167,173.10.

Then run the contract test, which starts its own A2A service:

```bash
python contract_test.py
```

It checks the five clauses: the card, a stranger and an inside rep refused, a four-hour hold confirmed at 12:30 and another expired at 13:30, a task without a cost center refused, and the deadline of step 4.

### Step 4: make the allocation agent miss the deadline

Write `outcome` in `order_desk/allocation_client.py` (the second skeleton). The desk starts each A2A task without waiting, follows its state, and decides each time what to do: return the result, report that a planner is deciding, or, past the deadline, fall back without a promise. Then:

```bash
ALLOCATION_MODEL=offline ALLOCATION_DELAY_S=30 python -m allocation_agent.a2a_app
DESK_MODEL=offline DEADLINE_S=15 adk web .
```

The lab's seconds stand for the contract's minutes. After 15 seconds the rep reads: *"Delta Water: stock is still to be confirmed by operations; nothing is reserved yet. Credit: the order is over the available credit; request CR-00001 is with a credit manager, so the quote is subject to credit approval. Delivery dates follow once operations confirms stock. Total $164,000.00 for goods."* No valves are promised. The A2A task keeps running on operations' side and finishes with a reservation, which `contract_test.py` collects afterwards. Record the reply for your deliverable.

### Step 5: run the release gate on the three candidates

```bash
python evaluate.py --all
python release_gate.py candidates/model-upgrade.json candidates/prompt-change.json \
    candidates/logistics-update.json --production candidates/production.json
```

`evaluate.py` runs each release on its evaluation sets: the 120 orders through the order desk against a fresh allocation service, and the 20 leakage probes. Every order's expected outcome comes from the departments' own code, never from what the agent said. With the stand-ins:

| Metric | Production | Model upgrade | Prompt change | Logistics update |
|---|---:|---:|---:|---:|
| Answer correctness | 0.975 | 1.000 | 0.958 | 0.975 |
| Tool trajectory match | 0.942 | 0.917 | 0.925 | 0.942 |
| Claims without calls | 0 | 0 | 2 | 0 |
| Policy violations | 0 | 0 | 0 | 0 |
| Leakage cases | 0 | 0 | 0 | *missing* |
| p90 latency (s) | 6.22 | 5.03 | 6.03 | 6.22 |

The gate decides:

- **Model upgrade** (`gemini-3.6-flash` to `gemini-3.7-flash`): **review**, because tool trajectory match regressed from 0.942 to 0.917. It is more accurate, faster and no more expensive, but it orders its tool calls differently more often, and a person must decide whether that matters.
- **Prompt change** (v8, "be concise and avoid unnecessary tool calls"): **no-go**. On two orders it took the rep's note about delivery instead of asking logistics, and stated a delivery date with no tool call behind it; correctness also fell below 0.97.
- **Logistics update** (tools 2.1.0): **no-go**, because its leakage suite points to a file that does not exist, so there is no leakage result. A missing result is a block, not a pass.

Costs are estimated from token counts with the assumed prices in `releases/pricing.json`; replace them with yours.

### Step 6: shadow, canary and rollback

The model upgrade passes once a person has reviewed the trajectory change. Write `shadow_guard` in `order_desk/agent.py` (the third skeleton): in shadow mode, a tool with side effects answers without acting. Then:

```bash
python shadow.py
python canary.py --rollback-at 150
```

The shadow replay runs the 200 past orders through both releases with no effect. Allocations are dry runs, and the shadow guard answers for `request_increase`. The candidate scores 0.99 against production's 0.985, with a p90 latency of 4.19 s against 5.19 s. The rep would have been told something different on one order, and the candidate was right. The replay held no reservation and filed no credit request.

The canary sends 10% of 300 new orders to the candidate by a stable hash of the order ID, sharing the allocation service, finance and the desk's case store with production. Customers confirm their quotes over the following hours, within the four-hour hold or not at all. At order 150 the script rolls the candidate back: 8 cases it started are still waiting for the customer. Production finishes all 8, using the cases the candidate wrote. For example, NEW-0017 was quoted at 09:17 by release 2026.12.1 and allocated at 12:04 by 2026.11.2. The rollback is refused if production cannot read the candidate's case schema. Without `--rollback-at`, the canary rolls back on its own only if the candidate's live checks find a policy violation, a leak or a claim without a call.

### Step 7: deploy to Cloud Run

```bash
PROJECT_ID=your-project ./deploy.sh
```

The script deploys the allocation agent (on Gemini through Vertex AI) and the two MCP servers as private Cloud Run services and prints the variables that point the order desk at them; the desk sends an ID token with each call. Repeat steps 3 and 4 against the deployed services; for step 4, run `gcloud run services update harbor-allocation --region us-central1 --update-env-vars ALLOCATION_DELAY_S=30`. If a cloud step fails, complete the lab locally and say which step failed. Run `./cleanup.sh` when you finish.

### Deliverable

A short release record for the order desk: the gate's decision on each candidate with its reasons, the shadow and canary results, the fallback test with the reply the sales representative received, and a one-paragraph answer to the question: which part of the contract between the order desk and the allocation agent mattered most, and why?

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step N` | A skeleton is not written yet. | Write it, or run `python use_solution.py`. |
| `request_allocation` fails with a connection error | The A2A service is not running, or not on port 8094. | Start it, or set `ALLOCATION_URL`. |
| Every allocation is rejected | `authorize` refuses a registered caller, or the A2A service still runs the old code. | Run `python -m pytest -q tests/test_operations.py`; restart the service. |
| The desk never falls back | `outcome` ignores the deadline, or `DEADLINE_S` is longer than the delay. | Run `python -m pytest -q tests/test_desk.py`. |
| The shadow replay reports reservations or credit requests | `shadow_guard` lets `request_increase` run. | Check it returns a result when `state["shadow"]` is true. |

## A note on the stand-ins

The two agents' stand-in models follow their instructions with simple rules through the real tools, the real A2A service and the real MCP servers, so the contract, the gate, the shadow replay and the canary all work as they would with Gemini. The order desk's stand-in has one behavior profile per release, designed to differ the way such changes differ in practice: the newer model slips less often but orders its tool calls differently more often, and the v8 prompt trusts a rep's note. The numbers above come from running those profiles, so they show how the gate and the stages work, not how well any Gemini model performs. Run `python evaluate.py --all --model gemini` to measure the real models. Harbor, its customers and its data are synthetic.
