"""Generate one-page infographics (letter size) for every chapter of
Designing Agentic AI Solutions.  Run:  python3 make.py  ->  html/ and pdf/."""
import html, os, sys

BOOK = "Designing Agentic AI Solutions"
CSS = open(os.path.join(os.path.dirname(__file__), "style.css")).read()
COLORS = ["blue", "green", "amber", "gray", "red", "purple"]


def page(kicker, title, sub, body):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="page"><header><div class="kicker">{kicker}</div><h1>{title}</h1>
<div class="sub">{sub}</div></header><main>{body}</main></div></body></html>"""


def stats(items, heading="The situation"):
    cells = "".join(f'<div class="card stat"><div class="num">{n}</div><div class="lbl">{l}</div></div>' for n, l in items)
    return f'<section><h2>{heading}</h2><div class="grid4">{cells}</div></section>'


def questions(qs):
    return '<section class="qs"><h2>Questions this chapter answers</h2><ol>' + "".join(f"<li>{q}</li>" for q in qs) + "</ol></section>"


def lessons(items, heading="Six lessons"):
    cells = "".join(
        f'<div class="card lesson {COLORS[i % 6]}"><h3>{i+1} · {t}</h3><p>{d}</p></div>' for i, (t, d) in enumerate(items))
    return f'<section><h2>{heading}</h2><div class="grid2">{cells}</div></section>'


def closing(key, side_title, side_text, remember):
    return f"""<section><div class="row" style="margin-bottom:8pt">
<div class="card peach"><h2 style="margin-bottom:3pt">Key idea</h2><p>{key}</p></div>
<div class="card"><h2 style="margin-bottom:3pt">{side_title}</h2><p>{side_text}</p></div></div>
<div class="remember"><span class="tag">REMEMBER</span><span>{remember}</span></div></section>"""


def case_page(c):
    body = stats(c["stats"], c.get("stats_heading", "The situation")) + questions(c["questions"]) + \
        lessons(c["lessons"]) + closing(c["key"], c["side_title"], c["side_text"], c["remember"])
    return page(c["kicker"], c["title"], c["sub"], body)


# ---------------------------------------------------------------------------
# Chapter 1
# ---------------------------------------------------------------------------
def chapter1():
    body = """
<section><h2>1 · Two demos on a Friday afternoon</h2>
<p class="lead">About 2,400 refund requests a week reach Lakeshore Bank's servicing desk, and each waits about three business days. Two teams had two weeks to show what AI could do.</p>
<div class="row">
<div class="card"><h3>Team A built an agent <span class="badge no">Not funded</span></h3><ul>
<li>One agent had fourteen tools and a long prompt.</li>
<li>The $250 approval limit lived only in the prompt.</li>
<li>It paid $412 for a hotel hold that was not a charge.</li>
<li>Its cost per case was “probably a few cents”.</li></ul></div>
<div class="card"><h3>Team B designed a solution <span class="badge yes">Funded</span></h3><ul>
<li>One agent investigates; code enforces the rules.</li>
<li>The credit server enforces the $250 limit again.</li>
<li>It spotted the hold and refunded only the $35 fee.</li>
<li>It brought a diagram, a comparison and a plan.</li></ul></div>
</div></section>

<section><h2>2 · What a language model cannot do on its own</h2><div class="grid4">
<div class="card amber"><h3>Know the company</h3><p class="small">It has never seen the policy or the account, so it may answer fluently and wrongly.</p></div>
<div class="card blue"><h3>Act</h3><p class="small">It only writes text. It cannot post a credit, though it may claim it did.</p></div>
<div class="card green"><h3>Reach systems</h3><p class="small">It has no standard way to connect to the bank's systems.</p></div>
<div class="card gray"><h3>Guarantee rules</h3><p class="small">It follows the $250 limit by probability, so most of the time but not always.</p></div>
</div><p class="small" style="margin-top:4pt">Chapter 2 fills each gap with a building block: RAG, an agent with tools, MCP and plain code.</p></section>

<section><div class="row">
<div class="card"><h2>3 · How much should the model decide?</h2><div class="levels tight">
<div class="lv0"><b>0</b> Rules only: code decides everything</div>
<div class="lv1"><b>1</b> Single model call: the model fills in one step</div>
<div class="lv2"><b>2</b> Fixed workflow with model steps</div>
<div class="lv3"><b>3</b> Routed workflow: a model picks a path</div>
<div class="lv4"><b>4</b> Tool-using agent that may act</div>
<div class="lv5"><b>5</b> Multi-agent system</div></div>
<p class="small" style="margin-top:4pt"><b>Least sufficient autonomy:</b> give each step the lowest level that meets its quality target.</p></div>
<div class="card"><h2>4 · What a company runs on</h2>
<p class="small" style="margin-bottom:4pt">Every fact has one official home, its <b>system of record</b>, which programs reach through its API.</p>
<ul class="small"><li><b>Core banking</b> holds balances, fees and credits.</li>
<li><b>The card platform</b> holds card charges and holds.</li>
<li><b>The CRM</b> holds customers, cases and complaints.</li>
<li><b>Policy text</b> is written for people to read.</li></ul>
<p class="small" style="margin-top:4pt">A good design never keeps its own copy of the facts.</p></div>
</div></section>

<section><div class="grid3">
<div class="card"><h2>5 · Five design skills</h2><ul class="small">
<li><b>Decomposition:</b> what kind of work?</li><li><b>Boundaries:</b> who decides what?</li>
<li><b>Trade-offs:</b> why this design?</li><li><b>Production:</b> can we run and watch it?</li>
<li><b>Business case:</b> is it worth it?</li></ul></div>
<div class="card"><h2>6 · Four deliverables</h2><ul class="small">
<li><b>Design table:</b> who does each step</li><li><b>Trade-off table:</b> why this design</li>
<li><b>Deployment:</b> it runs and is tested</li><li><b>One-page memo:</b> value and risks</li></ul></div>
<div class="card"><h2>7 · Ten stages to production</h2>
<div class="chain tight"><span class="blue">Design</span><span class="green">Local build</span><span class="green">Tools via MCP</span><span class="green">Knowledge</span><span class="green">Evaluation</span><span class="purple">Deployment</span><span class="purple">State</span><span class="purple">Security</span><span class="purple">Observability</span><span class="purple">Operations</span></div>
<p class="small" style="margin-top:4pt">A demo stops after two or three of them.</p></div>
</div></section>

<div class="remember"><span class="tag">KEY IDEA</span><span>A demo proves that something can work. Production proves that it keeps working, safely and affordably, when real people use it every day.</span></div>
"""
    return page("Chapter 1 · Running example · Lakeshore Bank's refund desk",
                "From Building Agents to Designing Solutions",
                "Building an agent answers “Can we?” Designing a solution answers harder questions: “Should we? How exactly? Is it worth it? And what may the agent do without asking?”",
                body)


# ---------------------------------------------------------------------------
# Chapter 2
# ---------------------------------------------------------------------------
def chapter2():
    body = """
<section><h2>1 · Four building blocks, each with its own job</h2><div class="grid4">
<div class="card gray"><h3>Plain code</h3><p class="small"><b>Supplies</b> certainty: rules, amounts and routing.<br><b>Warning sign:</b> “never” or a dollar limit written into a prompt.</p></div>
<div class="card amber"><h3>RAG</h3><p class="small"><b>Supplies</b> knowledge from private, changing documents, with citations.<br><b>Warning sign:</b> searching by meaning for one exact record.</p></div>
<div class="card blue"><h3>Agent</h3><p class="small"><b>Supplies</b> judgment when the path cannot be fixed in advance.<br><b>Warning sign:</b> the agent takes the same steps every time.</p></div>
<div class="card green"><h3>MCP server</h3><p class="small"><b>Supplies</b> access to company systems, to read or to act.<br><b>Warning sign:</b> one tool can do anything, or has no limits.</p></div>
</div></section>

<section><div class="row">
<div class="card"><h2>2 · The agent loop</h2><ol class="small">
<li><b>Goal:</b> the customer's request and the agent's instructions.</li>
<li><b>The model decides</b> whether to call a tool or give its answer.</li>
<li><b>The framework runs the tool</b>; the model never runs code.</li>
<li><b>The result is added</b> to the conversation, and the loop repeats.</li>
<li><b>The final answer</b> goes to the customer.</li></ol>
<p class="small" style="margin-top:4pt">Limits on steps and cost end the loop if the model does not.</p></div>
<div class="card"><h2>3 · A tool that acts needs a fence</h2>
<p class="small" style="margin-bottom:4pt">A tool that reads can go wrong quietly. A tool that acts, such as <b>issue_credit</b>, has done its damage before anyone looks, so it must:</p>
<ul class="small"><li>enforce its own limits, whatever the model asks;</li><li>refuse to do the same thing twice;</li>
<li>write every call to a log; and</li><li>send anything above its limit to a person.</li></ul></div>
</div></section>

<section><div class="card"><h2>4 · Lakeshore's refund desk, step by step</h2><div class="steps">
<div><span class="n">1</span><span>Read the customer's message<span class="tag-chip blue">model call</span></span></div>
<div><span class="n">5</span><span>Check the $250 limit and refund rules<span class="tag-chip gray">code</span></span></div>
<div><span class="n">2</span><span>Check the request and route it<span class="tag-chip gray">code</span></span></div>
<div><span class="n">6</span><span>Approve exceptions above the limit<span class="tag-chip red">supervisor</span></span></div>
<div><span class="n">3</span><span>Look up fees and card entries<span class="tag-chip green">MCP</span></span></div>
<div><span class="n">7</span><span>Issue the credit<span class="tag-chip green">MCP</span></span></div>
<div><span class="n">4</span><span>Investigate a disputed charge<span class="tag-chip blue">agent</span></span></div>
<div><span class="n">8</span><span>Reply, citing the policy<span class="tag-chip blue">model call</span><span class="tag-chip amber">RAG</span></span></div>
</div><p class="small" style="margin-top:5pt">The model never sets an amount. Code enforces every rule twice, and retrieval only explains the policy to the customer.</p></div></section>

<section><div class="row">
<div class="card"><h2>5 · What one case costs</h2><table class="cost" style="width:100%">
<tr><td>Today, with no AI</td><td class="v">$22.80</td></tr>
<tr><td>Team B's design</td><td class="v">$3.65</td></tr>
<tr><td>Model costing ten times as much</td><td class="v">$4.10</td></tr>
<tr><td>Four cases in ten sent to a supervisor</td><td class="v">$7.25</td></tr></table>
<p class="small" style="margin-top:4pt">One wrong $412 credit wipes out the savings of about 22 cases.</p></div>
<div class="card"><h2>6 · Build it and run it</h2><ul class="small">
<li><b>ADK</b> defines a root agent with a model, an instruction and its tools.</li>
<li>A <b>tool filter</b> shows the agent only the tools its job requires.</li>
<li>A tool's <b>docstring</b> is all the model ever sees of the tool.</li>
<li>Agents run on <b>Agent Runtime</b>, <b>Cloud Run</b> or <b>GKE</b>.</li>
<li>Set a budget, step limits and a cleanup script first.</li></ul></div>
</div></section>

<div class="remember"><span class="tag">KEY IDEA</span><span>The model reads, investigates and writes the words. Code supplies every amount and enforces every rule. Retrieval explains the policy and cites it, and people make the decisions that belong to them.</span></div>
"""
    return page("Chapter 2 · Running example · Lakeshore Bank's refund desk",
                "The Building Blocks: Code, RAG, Agents and MCP",
                "Plain code, retrieval, agents and MCP servers each do the one job they are best at. Together they let an agent act on its own, but only inside limits that code draws.",
                body)


# ---------------------------------------------------------------------------
# Chapters 3 to 14
# ---------------------------------------------------------------------------
CASES = {
3: dict(kicker="Chapter 3 · Running example · Lakeshore Bank refunds", title="The Designer's Toolkit",
  sub="A seven-step method that turns a business goal into a design decision you can defend, before any capability is added.",
  stats=[("2,400", "refund requests a week"), ("18 min", "of an analyst's time per request"), ("3 days", "median wait for an answer"), ("5%", "of credits outside the policy")],
  questions=["What changes when an AI system can act, and not just answer?", "What are the seven steps from a business goal to a design decision?",
    "How do I write a design down so that everyone reads it the same way?", "Which two patterns recur, and which three traps should I avoid?",
    "How do I compare designs, find their weak points and record the decision?"],
  lessons=[("Capability creates obligations", "Once a system can act, every capability needs a boundary, a rule, a test and evidence."),
    ("Work from the business inward", "Start with the goal, the measures, the people and the systems, and choose technology last."),
    ("Ask four questions per step", "Is it judgment or a rule? What must be known? Which systems? Who must decide?"),
    ("Write it as a design table", "For each step, record who or what does it, what it may use and why it is there."),
    ("Score with business weights", "Compare designs on eight fixed criteria, and check how sensitive the winner is to the weights."),
    ("Walk the failures", "Look at tools, data and people as well as models, and record the decision and what would reverse it.")],
  key="A good failure walk-through looks at tools, data and people, not only at models. In Lakeshore's refund design, both changes it led to came from rules and data.",
  side_title="Practice · Your own process", side_text="Apply the seven steps to the process you broke down in Chapter 2, write two designs as design tables, and complete a trade-off table.",
  remember="Every action needs a chain of responsibility: a boundary that limits it, a rule for when it may be used, a test that the rule holds, and evidence that the test was passed."),
5: dict(kicker="Chapter 5 · Case · Alder & Finch · Retrieve-then-answer", title="Case: A Company Policy Assistant",
  sub="Employees need a correct, cited answer for their own country and grade within a minute, without ever seeing a restricted document.",
  stats=[("3,200", "employees in the US, the UK and Germany"), ("340", "policy documents on the intranet"), ("~25", "policies change every month"), ("2,600", "policy questions a month to four HR generalists")],
  questions=["How well does a published Google RAG sample hold up against the design method?", "How do you set KPIs for an information product without the deflection trap?",
    "How do you make retrieval permission-aware, current and cited?", "How do you deploy an ADK agent to Cloud Run safely for the first time?",
    "How do you measure retrieval separately from the answers it feeds?"],
  lessons=[("The sample leaves six decisions open", "Grounding, citations, user identity, access control, freshness and evaluation are all left to you."),
    ("Beware the deflection trap", "Count only resolved questions, and pair the count with sampled accuracy."),
    ("Filter before search, in code", "Access control comes from verified identity and from document metadata that has an owner."),
    ("Build the smaller design first", "When two designs tie and one extends the other, let pilot data decide on the extension."),
    ("Settle the first deployment", "Decide residency, least privilege, pinned model versions, private access and event-driven freshness."),
    ("Measure leakage at retrieval", "A restricted passage that reaches the model has already crossed its boundary.")],
  key="Who is asking comes from a verified sign-in, never from the conversation. Otherwise the filter is only as trustworthy as the prompt.",
  side_title="Lab 5 · Deploy and measure", side_text="Deploy the sample and the grounded design on the same policy library, and explain the difference in their scores by design decisions.",
  remember="Information products often have modest hard-dollar cases, so lead with the floor and present time savings and risk reduction as upside."),
6: dict(kicker="Chapter 6 · Case · Cymbal Home & Garden · Tool design", title="Case: Customer Support Triage",
  sub="Resolve routine contacts instantly with authoritative data, and hand everything else to people already triaged and summarized.",
  stats=[("52,000", "chat and e-mail contacts a month"), ("70", "support agents in two shifts"), ("$0.62", "cost of an agent minute"), ("63¢", "saved per contact by the hybrid design")],
  questions=["What makes an agent's tools and callbacks safe or unsafe?", "How do you design task-shaped, identity-safe, idempotent MCP tools?",
    "How can cost per contact, intent by intent, decide what to automate?", "How do you stop a containment KPI from being gamed?",
    "How do you evaluate what an agent does as well as what it says?"],
  lessons=[("Containment is not savings", "Measure cost per contact all-in, and pair containment with re-contact and satisfaction."),
    ("Let unit economics design it", "One deterministic path, order status, carried most of the savings."),
    ("Follow the tool-design principles", "Tools are task-shaped, take identity from context, validate inputs, enforce policy once and write idempotently."),
    ("Make wrong paths harmless", "When routing can fail, the tools on the wrong path should be unable to do harm."),
    ("Evaluate trajectories", "Check outcomes and tool calls, not just responses; a claim without a call is a failure."),
    ("Randomize the pilot", "High volume allows a randomized pilot, a far stronger answer than before-and-after.")],
  key="A tool that can be tested without a model is a tool whose behavior does not depend on a model.",
  side_title="Lab 6 · Tools you can trust", side_text="Build and test a returns server, connect an agent to it, and show by adversarial tests that the policy holds.",
  remember="The hybrid design resolves fewer contacts on its own than one agent (48% against 50%), yet costs 63 cents less per contact. What matters is the cost of every path."),
7: dict(kicker="Chapter 7 · Case · Meridian Foods · Approval gates", title="Case: Invoice to Payment",
  sub="Clean invoices flow through without a clerk, and people see only the invoices whose risk justifies their time.",
  stats=[("9,500", "supplier invoices a month"), ("$23M", "paid to suppliers each month"), ("35%", "of early-payment discounts captured today"), ("<6%", "of invoices reviewed under risk-scored routing")],
  questions=["What can go wrong in an event-driven approval workflow?", "Which items should a person review, and why is an amount rule wrong?",
    "What defines a good human checkpoint, and is the reviewer really reviewing?", "How do you build an ADK 2 graph workflow with a pause for a person?",
    "How do you roll out a workflow that moves money without risking money?"],
  lessons=[("Route by risk, not amount", "Risk-scored review checked under 6% of invoices and lost about as little as reviewing them all."),
    ("Five answers define a checkpoint", "Decide what the reviewer sees and may decide, who decides, what happens if nobody does, and how to detect rubber-stamping."),
    ("Fail closed where money moves", "Never approve by timeout, and take identity from the verified session, never from the payload."),
    ("Treat documents as untrusted", "Values that matter, such as bank details, never come from an incoming document."),
    ("Try every control", "A control that has not been tried is an assertion, not a control."),
    ("Shadow, then segment, then full", "Pilot money-moving workflows in shadow mode first, then on the safest segment.")],
  key="A checkpoint should be placed by risk, not by amount, and the risk signal is worth investing in.",
  side_title="Lab 7 · A checkpoint that holds", side_text="Run the risk-routed design in shadow mode on a synthetic month, set the threshold, and attack the checkpoint.",
  remember="Any step that releases money, grants access or changes a record of authority must treat every unexpected input as no."),
8: dict(kicker="Chapter 8 · Case · Parcelpoint · Events and observability", title="Case: IT Incident Response",
  sub="Every incident opens with correlated alerts, a brief of likely causes with evidence, and a short list of safe actions.",
  stats=[("140", "monitoring alerts a day"), ("8", "site-reliability engineers on call"), ("99.9%", "monthly availability promised to retailers"), ("⅓", "target cut in the time to restore service")],
  questions=["Why does a conversational agent struggle in a time-critical setting?", "What does a minute of downtime cost, phase by phase?",
    "Which actions may an agent take alone, by blast radius and reversibility?", "How do you watch an agent with traces, decision logs and its own SLOs?",
    "Why replay past incidents rather than ask the agent questions?"],
  lessons=[("Find the idle minutes", "Agents help most where people spend time without acting: acknowledgment and diagnosis."),
    ("Keep a safe-action catalog", "Tiers, blast-radius limits, context overrides and default denial are enforced by the server."),
    ("The agent proposes; the server verifies", "Write actions are checked by the action server, not trusted from the model."),
    ("Observe the observer", "Use traces, metrics, decision logs and outcome tracking, with SLOs for the agent itself."),
    ("Evaluate by replay", "Replay past incidents and run game days instead of asking questions."),
    ("Earn autonomy with evidence", "Choose the design that measures an unknown error rate, then promote autonomy.")],
  key="When one design's advantage rests on an error rate nobody has measured, choose the design that measures it.",
  side_title="Lab 8 · An agent you can watch", side_text="Build a triage agent with read-only telemetry tools, replay incidents, and give the agent a dashboard.",
  remember="An incident agent must not depend on what it observes: if the platform is down, the agent that diagnoses it must still run."),
9: dict(kicker="Chapter 9 · Case · Northgate · Evaluation", title="Case: Credit Card Fraud Review",
  sub="Analysts get each flagged transaction with a faithful summary of why the model flagged it, so they review more and block less.",
  stats=[("600,000", "online transactions a day"), ("100 ms", "to answer each authorization"), ("30%", "growth in the analyst queue in a year"), ("6 min", "for each manual review today")],
  questions=["Where should a language model sit in a fraud system, and where never?", "How do you offer an anomaly model to an agent as an MCP tool?",
    "How do you set block and review thresholds when errors cost differently?", "How do you check that an explanation matches what the model used?",
    "How do you evaluate when labels arrive months late?"],
  lessons=[("Keep models out of the fast path", "Put language models where they save human time, never in a 100 ms decision."),
    ("Offer score and reasons as a tool", "A read-only MCP tool returns the score and the reasons recorded at decision time."),
    ("Capacity decides outcomes", "Faster review lets the block threshold rise, which helps customers."),
    ("Optimize total cost jointly", "Asymmetric costs set the thresholds; recompute them when costs or capacity change."),
    ("Check explanations for faithfulness", "Check cited reasons mechanically, and sample the prose."),
    ("Evaluate on decisions", "Use time-based splits, mature labels and tests for automation bias.")],
  key="The agent is not a substitute for the model. It makes people faster; only a better model makes the fraud signal better.",
  side_title="Lab 9 · Evaluating what matters", side_text="Build the scoring server and the case agent, and produce an evaluation that a model risk manager would accept.",
  remember="Accuracy means nothing when fraud is rare. Judge a fraud system by the decisions it changes and what they cost."),
10: dict(kicker="Chapter 10 · Case · Coral Air · State, memory and handoff", title="Case: Airline Disruption Rebooking",
  sub="Disrupted passengers confirm a new plan, care and compensation in a conversation that starts the moment the flight is cancelled.",
  stats=[("120", "flights cancelled by one storm"), ("9,600", "passengers disrupted in an afternoon"), ("60%", "of them contact the airline"), ("EU261", "sets fixed compensation rules")],
  questions=["Why can the value of automation jump suddenly in a surge?", "How do several agents hand a case to one another without losing it?",
    "Where should each piece of state live, and for how long?", "How do you hold scarce seats safely when thousands want them?",
    "Why compute legal entitlements in code and only explain them by agents?"],
  lessons=[("Surge value is non-linear", "Below the break-even share, queues grow for hours; just above it, they nearly vanish."),
    ("A handoff needs a typed case", "One owner at a time, a system of record, and a fixed set of allowed transitions."),
    ("Decide where state lives", "Sessions hold conversations, not cases; the case lives where every channel can see it."),
    ("Hold seats; don't promise them", "Holds expire and are idempotent, and agents describe holds without promising seats."),
    ("Compute entitlements in code", "Compensation is computed by rules and only explained by agents."),
    ("Simulate rare events", "Check the simulator against reality, and test degradation as well as success.")],
  key="In a surge, value is not proportional to automation. Below the break-even share, queues grow for hours; just above it, they nearly vanish.",
  side_title="Lab 10 · Surviving the storm", side_text="Build the three handoff agents with a case store and a contract, and run a scaled-down storm replay.",
  remember="The case is not in the session. Sessions hold conversations; the case lives in a system of record that every channel and person can see."),
11: dict(kicker="Chapter 11 · Case · Kestrel Bank · Security and governance", title="Case: KYC and AML Onboarding",
  sub="Low-risk applicants who pass every deterministic check are approved by rule within hours, and analysts get every other file assembled.",
  stats=[("6,000", "business applications a month"), ("25%", "ownership makes a beneficial owner"), ("5 years", "of records kept for examiners"), ("4", "controls evidenced in the lab")],
  questions=["How do attackers reach an agent, including through documents it reads?", "How do you give each agent and tool only the access it needs?",
    "Which decisions are automated, which assisted, and which reserved to people by law?", "How do you build an audit trail that reveals tampering?",
    "How do you present a design to an examiner as controls with tests?"],
  lessons=[("Threat-model the design table", "Steps that read untrusted input and tools that touch value are where attacks land."),
    ("Readers do not act", "A component that reads untrusted content gets no tools and returns only typed data."),
    ("Write a permission matrix", "Least privilege on one page exposes over-privilege that code review hides."),
    ("Constraints remove designs", "A design that breaks a law is not scored lower; it is out."),
    ("Keep tamper-evident audit trails", "Record the actor and version, reference evidence by hash, and make changes evident."),
    ("Give controls owners and tests", "Keep tail-risk decisions with people, and make every control testable.")],
  key="Constraints remove designs before any scoring. A design that breaks a law or a validated-model rule does not get a lower score; it is out.",
  side_title="Lab 11 · Controls you can show", side_text="Build the document agent, the routing rule and the audit trail, and produce evidence for four controls.",
  remember="A component that reads untrusted content should have no tools that change anything. Separate reading from acting, and connect them only through validated, typed data."),
12: dict(kicker="Chapter 12 · Case · Greenleaf Grocers · Cost and latency", title="Case: Demand Forecasting and Replenishment",
  sub="Every series gets a probabilistic forecast and an order set by its economics, and planners look only where something unusual happens.",
  stats=[("480,000", "store–product forecasts a night"), ("4 a.m.", "deadline for every order"), ("6.8%", "of fresh sales thrown away"), ("~$1", "to forecast every series each night")],
  questions=["How do you serve a time-series foundation model through MCP?", "Why is ordering the expected demand wrong for perishable food?",
    "Where does an agent pay for itself in 480,000 nightly forecasts?", "What will the nightly pipeline cost, and how much of it is the agent?",
    "Why must a new model beat a simple baseline on your own data?"],
  lessons=[("Batch the predictable", "Forecasting every series costs about a dollar a night; an agent per series would cost millions."),
    ("Reserve agents for exceptions", "Planners and agents look only at series where something unusual is happening."),
    ("Serve stored results", "MCP tools serve stored forecasts, and inference runs on demand only for bounded what-ifs."),
    ("Order the right quantile", "For perishables, order the quantile at the critical ratio, not the mean."),
    ("Beat the baseline first", "A new model must win on the company's own backtest, with the rule written in advance."),
    ("Treat the timeline as an SLO", "A nightly pipeline needs a fallback at every stage.")],
  key="Batch the predictable; reserve agents for the exceptional.",
  side_title="Lab 12 · Beat the baseline", side_text="Backtest a time-series foundation model against statistical baselines, and serve the winner through MCP.",
  remember="Waste and stockouts can fall together when each product's order is set by its own economics, not by a moving average."),
13: dict(kicker="Chapter 13 · Case · Summit Regional Bank · Build or buy, deployment", title="Case: Commercial Loan Underwriting Memo",
  sub="A complete, cited first draft of each memo section is ready when the analyst starts, without any change in who decides.",
  stats=[("4,400", "credit memos and reviews a year"), ("15–40", "pages in each memo"), ("3.5 days", "of analyst time per new memo"), ("12 days", "from application to decision today")],
  questions=["Should a bank build or buy, once total cost, risk and control are counted?", "How do you generate a long document where every number comes from a tool?",
    "How do you let one agent critique another without looping forever?", "Should each part run on Agent Runtime, Cloud Run or GKE?",
    "How do you evaluate professional documents with the people who rely on them?"],
  lessons=[("Decide on total cost of ownership", "Include operations staff and exit costs, plus control, data and flexibility."),
    ("People dominate the cost", "Over three years, operations staff usually cost more than hosting and models."),
    ("Numbers from tools, claims cited", "A guardrail checks that every number came from a tool and every claim cites a source."),
    ("Reflect with a checklist", "The checklist is both the critic's instruction and its rubric, with a hard round limit."),
    ("Deploy by shape", "Run a long-running agent, a stateless tool or a batch job where each fits, and keep business logic portable."),
    ("Evaluate blind", "Have the professionals who rely on the documents judge them, and keep the set.")],
  key="The model writes the words; tools supply the numbers; a guardrail checks that every number came from a tool.",
  side_title="Lab 13 · Decide where it runs", side_text="Deploy the agents to Agent Runtime and the calculation server to Cloud Run, and measure what each costs.",
  remember="Count the people who run a system, not just the servers it runs on."),
14: dict(kicker="Chapter 14 · Operating at scale · Harbor, two years later", title="Running Many Agents: Cross-Department Operations",
  sub="Many agents, owned by different departments, must work together when Delta Water urgently needs 400 valves after a burst water main.",
  stats_heading="The choices",
  stats=[("Workflow", "when one team owns everything"), ("MCP tool", "when you need a function"), ("A2A agent", "when you need the owner's judgment"), ("Gates", "that fail closed on every release")],
  questions=["When should agents talk through A2A, through MCP tools, or in one workflow?", "What must two teams agree on before one team's agent may call the other's?",
    "How do you release a change when models, tools and evaluation sets all change?", "Who should own what in a company that runs many agents?",
    "What decides whether people actually adopt what was built?"],
  lessons=[("Write contracts between agents", "Agree on narrow versioned skills, propagated identity, expiring proposals, deadlines and fallbacks."),
    ("Release everything together", "Code, instructions, models, tools, knowledge and evaluation sets pass gates that fail closed."),
    ("Shadow, canary, stages", "Rollback needs state compatibility and reversible side effects."),
    ("Keep the operating model proportionate", "Solution owners, a platform team, system owners and a risk-tiered review board share the work."),
    ("Adoption decides value", "Design with the people affected, say what happens to freed time, and measure adoption."),
    ("Judge the answer and the path", "A right answer reached by a wrong path is still a failure.")],
  key="Call a tool when you need a function. Ask an agent when you need the owning team's judgment. A missing result is a failed result.",
  side_title="Capstone project · on the website", side_text="For courses, teams design, build and defend a cross-department solution of their own with the full method.",
  remember="Make every new power come with a boundary, every boundary come with a test, and every important claim come with evidence."),
}

# ---------------------------------------------------------------------------
# Chapter 4: one card per chapter question, each showing the tool that answers it
# ---------------------------------------------------------------------------
CH4_CSS = """
.q4 { padding: 6pt 9pt; }
.q4 h3 { font-size: 9.6pt; margin-bottom: 1pt; display: flex; gap: 6pt; align-items: baseline; }
.q4 h3 .qn { flex: none; color: #fff; background: #16233a; border-radius: 50%; width: 14pt; height: 14pt; font-size: 7.8pt;
  display: inline-flex; align-items: center; justify-content: center; }
.q4 .tool { font-size: 7.8pt; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: #c2541b; margin: 1pt 0 3pt 20pt; }
.q4 ul { font-size: 8.5pt; color: #2c3746; padding-left: 11pt; }
.q4 li { margin: 0.8pt 0; }
.q4 p { font-size: 8.5pt; color: #2c3746; }
.mini { display: grid; gap: 3pt; margin-top: 2pt; }
.mini.c2 { grid-template-columns: 1fr 1fr; } .mini.c3 { grid-template-columns: 1fr 1fr 1fr; } .mini.c4 { grid-template-columns: repeat(4, 1fr); }
.mini div { border-radius: 5pt; padding: 2.5pt 5pt; font-size: 7.9pt; line-height: 1.28; }
.mini b { display: block; font-size: 8.2pt; }
.eq { background: #fff; border: 1px dashed #c9c2b4; border-radius: 6pt; padding: 3pt 4pt; font-size: 7.9pt; white-space: nowrap; text-align: center; margin: 2pt 0 3pt; }
.eq span { display: inline-block; padding: 0 3pt; border-radius: 3pt; }
.flow { display: flex; align-items: center; gap: 3pt; font-size: 7.9pt; margin: 2pt 0 3pt; }
.flow span { padding: 2pt 5pt; border-radius: 4pt; text-align: center; }
.flow i { font-style: normal; color: #8a8f99; }
.memo { background: #fff; border: 1px solid #b9b2a6; border-radius: 4pt; padding: 6pt 9pt; font-size: 8.1pt; line-height: 1.3;
  box-shadow: 2pt 2pt 0 #e3ded4; }
.memo .hd { display: flex; justify-content: space-between; border-bottom: 1px solid #c9c2b4; padding-bottom: 2.5pt; margin-bottom: 3pt; font-size: 7.8pt; color: #4a5566; }
.memo .ln { display: flex; gap: 6pt; margin: 1.6pt 0; }
.memo .ln b { flex: none; width: 86pt; color: #16233a; }
.memo .ln span { color: #3c4858; }
.memo .note { margin-top: 3pt; font-size: 7.6pt; color: #7a6f60; font-style: italic; }
.outcomes { display: flex; gap: 4pt; margin-top: 4pt; }
.outcomes span { flex: 1; text-align: center; font-size: 7.9pt; font-weight: 600; padding: 2pt 0; border-radius: 4pt; }
"""


QEXTRA = """
.q4 .tool { margin-left: 0; }
.tbl { width: 100%; border-collapse: collapse; font-size: 7.7pt; line-height: 1.22; margin: 2pt 0 3pt; background: #fff; border-radius: 5pt; overflow: hidden; }
.tbl th { text-align: left; font-weight: 700; font-size: 7.4pt; color: #16233a; background: rgba(22,35,58,.07); padding: 2pt 4pt; }
.tbl td { padding: 1.6pt 4pt; border-top: 1px solid #eee9df; vertical-align: top; color: #2c3746; }
.tbl.mono td:nth-child(2) { font-family: "DejaVu Sans Mono", monospace; font-size: 7.1pt; }
.tbl.mono2 td { font-family: "DejaVu Sans Mono", monospace; font-size: 6.9pt; }
.tbl.mono1 td:first-child { font-family: "DejaVu Sans Mono", monospace; font-size: 6.9pt; }
.tbl.mono2b td:nth-child(2) { font-family: "DejaVu Sans Mono", monospace; font-size: 7pt; }
.chip { display: inline-block; font-size: 7.2pt; font-weight: 600; padding: 0 5pt; border-radius: 5pt; white-space: nowrap; }
.chips { display: flex; flex-wrap: wrap; gap: 3pt; margin: 2pt 0 3pt; }
.chips span { background: #fff; border-radius: 5pt; padding: 1.5pt 6pt; font-size: 7.9pt; font-weight: 600; color: #16233a; }
.small2 { font-size: 8.1pt !important; color: #3c4858; line-height: 1.3; }
.bigstat { display: flex; align-items: center; gap: 8pt; margin: 4pt 0; }
.bigstat div { flex: 1; background: #fff; border-radius: 6pt; padding: 3pt 7pt; font-size: 7.9pt; color: #4a5566; }
.bigstat b { display: block; font-family: "Inter Display","Inter"; font-size: 14pt; color: #16233a; line-height: 1.1; }
main > section.fill { flex: 1; display: flex; } .measure main > section.fill { flex: none; } .measure .col > .card { flex: none; } .measure .cols { align-items: flex-start; } main > section.fill > .cols { flex: 1; }
.cols { display: flex; gap: 7pt; } .col { flex: 1; display: flex; flex-direction: column; gap: 7pt; } .col > .card { flex: 1; }
.bigstat i { font-style: normal; color: #8a8f99; font-size: 8pt; }
"""


# ---- shared helpers for the question-by-question pages -------------------
C = dict(red="#f4d3cc", amber="#f7e9cc", green="#cfe9d7", blue="#dfe9f5", purple="#e7e1f2", gray="#e9e6e0", teal="#d6eeee")


def chip(color, text):
    return f'<span class="chip" style="background:{C.get(color, color)}">{text}</span>'


def tbl(head, rows, cls=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    r = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f'<table class="tbl {cls}"><tr>{h}</tr>{r}</table>'


def qcard(n, color, question, tool, inner, style=""):
    return (f'<div class="card q4 {color}" style="{style}"><h3><span class="qn">{n}</span>{question}</h3>'
            f'<div class="tool">Tool: {tool}</div>{inner}</div>')


def note(text):
    return f'<p class="small2">{text}</p>'


def qpage(kicker, title, sub, left, right, bottom, remember, css=""):
    body = ('<section class="fill"><div class="cols"><div class="col">' + "".join(left) + '</div><div class="col">' + "".join(right) +
            '</div></div></section>' + (f"<section>{bottom}</section>" if bottom else "") +
            f'<div class="remember"><span class="tag">REMEMBER</span><span>{remember}</span></div>')
    return page(kicker, title, sub, body).replace("</style>", CH4_CSS + QEXTRA + css + "</style>", 1)

def chapter4():
    T = lambda c, t: f'<span class="chip" style="background:{c}">{t}</span>'
    RED, AMB, GRN, BLU, PUR, GRY, TEA = "#f4d3cc", "#f7e9cc", "#cfe9d7", "#dfe9f5", "#e7e1f2", "#e9e6e0", "#d6eeee"
    body = f"""
<section><div class="cols"><div class="col">
<div class="card q4 blue"><h3><span class="qn">1</span>Where do the time, money and mistakes go?</h3>
<div class="tool">Tool: the current-process map</div>
<p>One row per step with its <b>touch time</b>, <b>wait time</b> and <b>error points</b>. Use system timestamps, report the median and the 90th percentile, and sample finished work for errors.</p>
<div class="bigstat"><div><b>18 min</b>of work</div><i>vs</i><div><b>3 days</b>of waiting</div></div>
<p class="small2">Lakeshore (Table 4.2): the delay is queues, so redesign pays there. Measure before the pilot.</p></div>
<div class="card q4 amber"><h3><span class="qn">3</span>How will we know it worked?</h3>
<div class="tool">Tool: guarded KPIs and the KPI tree</div>
<div class="chips"><span>Business-facing</span><span>Measured today</span><span>Movable</span><span>Paired with a guard</span><span>Three to five</span></div>
<div class="flow"><span style="background:#fff"><b>Business result</b></span><i>&rarr;</i><span style="background:#fff">Operational KPIs</span><i>&rarr;</i><span style="background:#fff">Technical metrics, one step each</span></div>
<p class="small2">Lakeshore pairs speed with two guards, so speed cannot be bought with quality.</p></div>
<div class="card q4 red"><h3><span class="qn">5</span>Which mistakes hurt most?</h3>
<div class="tool">Tool: unit cost and risk register &middot; Table 4.7</div>
<div class="eq">Unit cost = <span style="background:#dfe9f5">run cost</span> + <span style="background:#dcefe2">human time</span> + <span style="background:#f4dcd6">expected error cost</span></div>
<p class="small2">Errors are asymmetric: a missed exception costs about <b>$400</b>, a needless review about <b>$12</b>. Minimize error cost, not error count, and set budgets in advance.</p>
<table class="tbl"><tr><th>Risk</th><th>Kind</th><th>Response</th><th>Owner</th></tr>
<tr><td>Wrong credit</td><td>{T(RED,"Financial")}</td><td>Limits in code</td><td>Risk officer</td></tr>
<tr><td>Bypassed</td><td>{T(PUR,"Adoption")}</td><td>Measure usage</td><td>Customer ops</td></tr>
<tr><td>Data leak</td><td>{T(BLU,"Privacy")}</td><td>Own cloud only</td><td>Info security</td></tr>
<tr><td>No retention</td><td>{T(AMB,"Business")}</td><td>Floor case first</td><td>Customer ops</td></tr></table></div>
</div><div class="col">
<div class="card q4 green"><h3><span class="qn">2</span>Who cares, and what does each need?</h3>
<div class="tool">Tool: four stakeholder roles &middot; Table 4.3</div>
<table class="tbl"><tr><th>Role</th><th>At Lakeshore</th><th>Needs</th></tr>
<tr><td>{T(BLU,"Sponsor")}</td><td>Customer ops head</td><td>A credible case, a clear ask</td></tr>
<tr><td>{T(GRN,"Users")}</td><td>Analysts, customers</td><td>Time saved, no surprises</td></tr>
<tr><td>{T(AMB,"Approvers")}</td><td>Supervisors, CRO</td><td>Approvals honored</td></tr>
<tr><td>{T(PUR,"Owners")}</td><td>System owners</td><td>Clear boundaries, procedures</td></tr></table>
<p class="small2">Every approver and owner needs a place in the design table.</p></div>
<div class="card q4 gray"><h3><span class="qn">4</span>What is it worth, and what does it rest on?</h3>
<div class="tool">Tool: value case and tornado analysis &middot; Table 4.5</div>
<table class="tbl"><tr><th>Benefit</th><th>Certainty</th><th>Watch for</th></tr>
<tr><td>Growth</td><td>{T(RED,"Least certain")}</td><td>Tempting to promise</td></tr>
<tr><td>Labor</td><td>{T(AMB,"Real, but")}</td><td>Cash only if time is used</td></tr>
<tr><td>Errors</td><td>{T(GRN,"Well measured")}</td><td>Errors leave a trail</td></tr>
<tr><td>Risk</td><td>{T(AMB,"Hard to value")}</td><td>Often the real reason</td></tr></table>
<p class="small2">The tornado chart shows Lakeshore's case swings on the fall in account closures ($1.6M&ndash;$6.4M). <b>Lead with the floor case</b> from measured inputs; the pilot tests the upside.</p></div>
<div class="card q4 purple"><h3><span class="qn">6</span>Who answers for what the agent does?</h3>
<div class="tool">Tool: the responsibility check &middot; Table 4.8</div>
<table class="tbl"><tr><th>Standard</th><th>The question it asks</th></tr>
<tr><td>{T(BLU,"Validity")}</td><td>Does it do what we claim, consistently?</td></tr>
<tr><td>{T(RED,"Safety")}</td><td>How much damage can one wrong action do?</td></tr>
<tr><td>{T(TEA,"Security")}</td><td>Can someone misuse or attack it?</td></tr>
<tr><td>{T(AMB,"Fairness")}</td><td>Are outcomes unjustly different across groups?</td></tr>
<tr><td>{T(PUR,"Privacy")}</td><td>Does it keep more personal data than needed?</td></tr></table>
<p class="small2"><b>Auditability:</b> a trail of the whole chain under one trace ID (Chapter 11). <b>Accountability:</b> an owner, limits in code, approval gates, a way to undo.</p></div>
</div></div></section>
<section><div class="row" style="align-items:stretch">
<div class="card q4 peach" style="flex:0.85"><h3><span class="qn">7</span>How do we try it safely, and ask for a yes?</h3>
<div class="tool">Tool: a six-part pilot plan</div>
<div class="mini c3">
<div style="background:#fff"><b>Scope</b>Chat requests</div>
<div style="background:#fff"><b>Comparison</b>Phone, branch</div>
<div style="background:#fff"><b>Duration</b>4 weeks</div>
<div style="background:#fff"><b>Go/no-go</b>Set in advance</div>
<div style="background:#fff"><b>Stop rule</b>Credit over limit</div>
<div style="background:#fff"><b>Owner</b>Customer ops</div></div>
<div class="outcomes"><span style="background:#cfe9d7">Go</span><span style="background:#f7e9cc">Iterate</span><span style="background:#f4d3cc">No-go</span></div></div>

<div style="flex:1.15; display:flex; flex-direction:column">
<div class="tool" style="font-size:7.8pt;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#c2541b;margin:0 0 3pt 2pt">Then ask with the one-page memo &middot; Figure 4.4</div>
<div class="memo" style="flex:1">
<div class="hd"><span><b>To:</b> the sponsor &nbsp; <b>Re:</b> request to pilot</span><span><b>Decide by:</b> a date</span></div>
<div class="ln"><b>1 · Recommendation</b><span>The ask and its cost, first</span></div>
<div class="ln"><b>2 · The problem</b><span>In the sponsor's numbers</span></div>
<div class="ln"><b>3 · What changes</b><span>Business terms; no &ldquo;agent&rdquo; or &ldquo;MCP&rdquo;</span></div>
<div class="ln"><b>4 · Value</b><span>Floor case, then upside to test</span></div>
<div class="ln"><b>5 · Risks, safeguards</b><span>What could fail, what stops it</span></div>
<div class="ln"><b>6 · Pilot and decision</b><span>Criteria and the decision owner</span></div>
<div class="ln"><b>7 · What we need</b><span>Budget, people, her decisions</span></div>
<div class="note">If the case does not fit on one page, it is not yet clear.</div>
</div></div>
</div></section>

<div class="remember"><span class="tag">REMEMBER</span><span>Answer the sponsor in the sponsor's numbers: a measured baseline, a floor-case value, priced mistakes, named owners, and a pilot whose criteria are set in advance.</span></div>
"""
    return page("Chapter 4 · Seven questions every sponsor asks",
                "The Business of AI Solutions",
                "Each question has a tool that answers it. Together they turn a sound design into a funded one.",
                body).replace("</style>", CH4_CSS + QEXTRA + "</style>", 1)


# ---------------------------------------------------------------------------
# Chapters 1-3, question by question
# ---------------------------------------------------------------------------
def q_chapter1():
    left = [
        qcard(1, "blue", "Two agents could move money. Why did the plainer one win?", "build versus design &middot; Table 1.1",
            tbl(["", "Team A built", "Team B designed"], [
                ["$250 limit", "In the prompt; broken", "In code and the server"],
                ["Policy change", "Edit prompt, hope", "Config; cites version"],
                ["Cost per case", "&ldquo;A few cents&rdquo;", "Estimated in advance"],
                ["Errors", "A wrong $412 credit", "Measured against today"],
                ["Outcome", chip("red", "Not funded"), chip("green", "Funded")]]) +
            note("Building asks <b>Can we?</b> Designing asks <b>Should we? How exactly? Is it worth it?</b> and, once it can act, <b>What may it do without asking?</b> Team B could also show what its agent did (<b>auditability</b>) and who answered for it (<b>accountability</b>).")),
        qcard(3, "amber", "What can a language model not do on its own?", "four gaps, four building blocks",
            tbl(["Gap", "Why", "Filled by"], [
                ["Know the company", "Never saw the policy", chip("amber", "RAG")],
                ["Act", "It only writes text", chip("blue", "Agent + tools")],
                ["Reach systems", "No standard connection", chip("green", "MCP")],
                ["Guarantee rules", "Follows them by probability", chip("gray", "Code")]]) +
            note("A hallucination looks exactly like a correct answer, so no amount the customer sees may come from the model.")),
    ]
    right = [
        qcard(2, "green", "What systems does a company run on?", "systems of record and APIs",
            note("Every fact has one official home, its <b>system of record</b>, which programs reach through its <b>API</b>.") +
            tbl(["System", "Holds"], [["Core banking", "Balances, fees, credits"], ["Card platform", "Charges and holds"],
                                      ["CRM", "Customers, cases, complaints"], ["Policy text", "Rules written for people"]]) +
            note("Most work is: find the information in the right system, apply the rules, record the result. A good design never keeps its own copy of the facts.")),
        qcard(4, "red", "How much should we let the model decide?", "the autonomy spectrum &middot; Table 1.3",
            tbl(["Level", "Who decides", "Refund-desk example"], [
                [chip("#d4ebdc", "0 Rules"), "Code", "Refuse credits over $250"],
                [chip("#e1efe5", "1 One call"), "Model fills one step", "Read the chat message"],
                [chip("#eeeeea", "2 Workflow"), "Fixed sequence", "Look up, check, reverse fee"],
                [chip("#f6e7c9", "3 Routed"), "Model picks a path", "Fee, dispute or fraud?"],
                [chip("#f5dcd5", "4 Agent"), "Model picks tools, acts", "Investigate a double charge"],
                [chip("#f0cfc7", "5 Multi-agent"), "Agents hand off", "Bank agent and merchant agent"]]) +
            note("<b>Least sufficient autonomy:</b> give each step the lowest level that meets its quality target.")),
    ]
    bottom = qcard(5, "purple", "What does it take to reach production?", "four deliverables and ten stages &middot; Table 1.2",
        '<div class="cols"><div class="col">' +
        tbl(["Deliverable", "Answers"], [[chip("blue", "Design table"), "What does each step do, and who does it?"],
                                         [chip("green", "Trade-off table"), "Why this design and not another?"],
                                         [chip("amber", "Deployment"), "Does it run, and can we test it?"],
                                         [chip("purple", "One-page memo"), "Is it worth it, and what could go wrong?"]]) +
        '</div><div class="col"><div class="chain tight" style="margin-top:2pt"><span class="blue">Design</span><span class="green">Local build</span><span class="green">Tools via MCP</span><span class="green">Knowledge</span><span class="green">Evaluation</span><span class="purple">Deployment</span><span class="purple">State</span><span class="purple">Security</span><span class="purple">Observability</span><span class="purple">Operations</span></div>' +
        note("A demo stops after two or three of these stages. Part I teaches the method; Part II applies it to ten business cases.") + '</div></div>')
    return qpage("Chapter 1 · Five questions before you build", "From Building Agents to Designing Solutions",
                 "Building an agent answers &ldquo;Can we?&rdquo; Designing a solution answers the harder questions a business must ask.",
                 left, right, bottom,
                 "A demo proves that something can work. Production proves that it keeps working, safely and affordably, when real people use it every day.")


def q_chapter2():
    left = [
        qcard(1, "blue", "How does each building block work, and how does it fail?", "the four building blocks &middot; Table 2.5",
            tbl(["Block", "Supplies", "Warning sign"], [
                [chip("gray", "Code"), "Certainty: rules, amounts, routing", "&ldquo;Never&rdquo; or a limit in a prompt"],
                [chip("amber", "RAG"), "Knowledge from private text, cited", "Searching for one exact record"],
                [chip("blue", "Agent"), "Judgment when the path varies", "Same three steps every time"],
                [chip("green", "MCP"), "Access to company systems", "One tool that can do anything"]]) +
            note("If a requirement says <i>never</i>, <i>always</i> or <i>must</i>, or contains a number, it belongs in code.")),
        qcard(3, "amber", "How do I break a process into steps and pick a block?", "decomposition by need &middot; Table 2.6",
            tbl(["Step at Lakeshore", "Need", "Block"], [
                ["Read the chat message", chip("blue", "Judgment"), "One model call"],
                ["Check and route the request", chip("gray", "Rule"), "Code"],
                ["Look up fees and charges", chip("green", "Action"), "MCP servers"],
                ["Investigate a disputed charge", chip("blue", "Judgment"), "Tool-using agent"],
                ["Check the $250 limit", chip("gray", "Rule"), "Code, from config"],
                ["Approve an exception", chip("red", "Person"), "Supervisor"],
                ["Reply, citing the policy", chip("amber", "Knowledge"), "Model + RAG; code fills amounts"]]) +
            note("Cost per case: <b>$22.80</b> today, <b>$3.65</b> with the design. One wrong $412 credit erases about 22 cases of savings.")),
    ]
    right = [
        qcard(2, "green", "Which actions may an agent take, and what fences them?", "the agent loop and five failures &middot; Table 2.3",
            '<div class="flow"><span style="background:#fff">Goal</span><i>&rarr;</i><span style="background:#fff">Model decides</span><i>&rarr;</i><span style="background:#fff">Framework runs the tool</span><i>&rarr;</i><span style="background:#fff">Result added; repeat</span></div>' +
            tbl(["Failure", "Remedy"], [["Wrong tool or input", "Fewer, task-shaped tools"], ["Unsupported claim", "Amounts only from tool results"],
                                        ["Looping", "Step and cost limits"], ["Drift or injection", "Limits enforced in code"],
                                        ["Overreach", "Tool enforces its limit; person above it"]]) +
            note("A tool that acts must enforce its own limit, refuse to repeat itself, log every call, and send anything above its limit to a person.")),
        qcard(4, "red", "How do I run a first agent with ADK and MCP?", "ADK, MCP tools and a trace &middot; Table 2.2",
            tbl(["Pass", "Tool the agent calls", "Result"], [
                ["1", "get_card_transactions", "Two $412 entries; one pending"],
                ["2", "get_hold_status", "A hotel hold, not a charge"],
                ["3", "get_fees", "A $35 overdraft fee"],
                ["4", "check_credit_policy", "Allowed, no supervisor"],
                ["5", "issue_credit", "Credit for $35 issued"]], "mono") +
            note("A <b>tool filter</b> shows the agent only the tools its job needs, and the <b>docstring</b> is all the model ever sees of a tool.")),
    ]
    bottom = qcard(5, "purple", "Which Google Cloud services will we use?", "services by need and deployment targets &middot; Tables 2.8&ndash;2.9",
        '<div class="cols"><div class="col">' +
        tbl(["Need", "Services"], [["Models", "Gemini on Agent Platform; Model Garden"], ["Knowledge", "RAG Engine, Vector Search, BigQuery"],
                                   ["Security", "IAM, Secret Manager, VPC Service Controls"], ["Observability", "Cloud Logging, Trace, Monitoring"]]) +
        '</div><div class="col">' +
        tbl(["Run agents on", "Best for"], [[chip("blue", "Agent Runtime"), "Least operations work; sessions built in"],
                                            [chip("green", "Cloud Run"), "Any container; MCP servers too"],
                                            [chip("gray", "GKE"), "Full control; rarely the first choice"]]) +
        note("Set a budget, step limits and a cleanup script before deploying: cloud bills do not stop on their own.") + '</div></div>')
    return qpage("Chapter 2 · Five questions about the building blocks", "The Building Blocks: Code, RAG, Agents and MCP",
                 "Each block does the one job it is best at. Together they let an agent act, but only inside limits that code draws.",
                 left, right, bottom,
                 "The model reads, investigates and writes the words. Code supplies every amount and enforces every rule. Retrieval cites the policy, and people make the decisions that belong to them.")


def q_chapter3():
    left = [
        qcard(1, "blue", "What changes when an AI system can act?", "the chain of responsibility",
            note("Answering can mislead; acting can spend money and change records. So every capability that acts carries four links:") +
            '<div class="flow"><span style="background:#fff"><b>Boundary</b><br>limits it</span><i>&rarr;</i><span style="background:#fff"><b>Rule</b><br>when it may act</span><i>&rarr;</i><span style="background:#fff"><b>Test</b><br>the rule holds</span><i>&rarr;</i><span style="background:#fff"><b>Evidence</b><br>it was passed</span></div>'),
        qcard(3, "amber", "How do I write a design down so everyone reads it the same way?", "the design table &middot; Table 3.3",
            tbl(["Lakeshore refund step", "Kind"], [
                ["Screen the customer's message", chip("teal", "Guardrail")], ["Fill in the request form", chip("blue", "Agent")],
                ["Investigate the charge or fee", chip("blue", "Agent")], ["Apply $250 limit, courtesy rule", chip("gray", "Code")],
                ["Approve exceptions", chip("red", "Person")], ["Issue the credit (server limit)", chip("blue", "Agent")],
                ["Check every amount in the reply", chip("teal", "Guardrail")]]) +
            '<div class="chips"><span>Bounded agents</span><span>Protected writes</span><span>Servers in front</span><span>Rules in code</span><span>Owned knowledge</span><span>Screened input</span><span>Complete branches</span><span>Justified steps</span></div>' +
            note("The eight checks a table must pass before a review.")),
    ]
    right = [
        qcard(2, "green", "What are the seven steps from goal to decision?", "the seven-step method &middot; Table 3.1",
            tbl(["Step", "Trap to avoid"], [
                ["1 Set goal and measures", "Starting from the technology"], ["2 List people and systems", "Forgetting people downstream"],
                ["3 Ask four questions per step", "Calling tedious work judgment"], ["4 Draft designs, write them down", "Drafting only your favorite"],
                ["5 Compare the designs", "Letting taste set the weights"], ["6 Walk through the failures", "Listing only model failures"],
                ["7 Record the decision", "Leaving reasons in heads"]]) +
            note("Step 3 asks: judgment or rule? What must be known? Which systems? Who must decide?")),
        qcard(4, "red", "Which patterns recur, and which traps should I avoid?", "two patterns, three traps",
            tbl(["", "What it is"], [
                [chip("green", "Retrieve-then-answer"), "Answer only from found passages, cited"],
                [chip("green", "Approval gate"), "Code decides what needs a person first"],
                [chip("red", "Do-everything agent"), "One agent, many tools: untestable"],
                [chip("red", "Policy in the prompt"), "Rules the model may ignore"],
                [chip("red", "Silent write"), "An action nobody checks or logs"]])),
    ]
    bottom = qcard(5, "purple", "How do I compare designs, find weak points and record the decision?", "trade-off table, failure walk, decision record &middot; Tables 3.6&ndash;3.8",
        '<div class="cols"><div class="col">' +
        tbl(["Criterion", "Weight", "Agent", "Reviewed", "Straight"], [
            ["Quality", "0.20", "2", "5", "4"], ["Speed", "0.20", "5", "2", "4"], ["Control and auditability", "0.15", "1", "5", "4"],
            ["Five other criteria", "0.45", "&hellip;", "&hellip;", "&hellip;"], ["<b>Weighted score</b>", "1.00", "<b>2.90</b>", "<b>3.75</b>", "<b>3.95</b>"]]) +
        '</div><div class="col">' +
        note("<b>Failure walk:</b> look at tools, data and people, not only models. Lakeshore's two design changes came from rules and data.") +
        note("<b>Decision record:</b> status and owner, options, decision, reasons, consequences, and the <b>reversal triggers</b> that would reopen it.") +
        note("A score of 3.95 against 3.75 is not a measurement; it makes assumptions visible.") + '</div></div>')
    return qpage("Chapter 3 · Five questions about design method", "The Designer's Toolkit",
                 "A seven-step method that turns a business goal into a design decision you can defend.",
                 left, right, bottom,
                 "Every action needs a chain of responsibility: a boundary that limits it, a rule for when it may be used, a test that the rule holds, and evidence that the test was passed.")


def q_chapter5():
    left = [
        qcard(1, "blue", "How well does a published Google RAG sample hold up?", "critique with the method &middot; Tables 5.5&ndash;5.6",
            tbl(["", "Sample", "Grounded", "Curated"], [
                ["Who is asking", "Unknown", "Verified sign-in", "Verified"],
                ["What it searches", "Everything", "Employee's own policies", "Approved answers first"],
                ["When unsure", "Answers anyway", "Says so; offers a ticket", "Same"],
                ["Citations", "None", "Every claim, checked", "Every answer"],
                ["<b>Weighted score</b>", "<b>2.45</b>", "<b>4.20</b>", "<b>4.25</b>"]]) +
            note("The sample fails the zero-leak constraint. <b>Sequence near ties:</b> build the smaller grounded design first and let its data decide whether curation is worth it.")),
        qcard(3, "amber", "How do you make retrieval permission-aware, current and cited?", "the grounded design table &middot; Table 5.4",
            tbl(["Step", "Kind"], [
                ["Sign in; look up country, grade, role", chip("gray", "Code")],
                ["Search with the profile filter; draft a cited answer", chip("blue", "Agent")],
                ["Check every citation was retrieved this turn", chip("teal", "Guardrail")],
                ["Offer an HR ticket when nothing is found", chip("red", "Person")],
                ["Re-index whenever a policy is published", chip("gray", "Code")]]) +
            note("Who is asking comes from a verified sign-in, never from the conversation. A search with no filter fails closed.")),
    ]
    right = [
        qcard(2, "green", "How do you set KPIs for an information product?", "paired KPIs and zero-budget risks &middot; Table 5.3",
            tbl(["Measure", "Target"], [
                [chip("blue", "Resolved without HR"), "50% of former tickets"],
                [chip("blue", "Answer accuracy"), "&ge; 97% (HR today: 93%)"],
                [chip("blue", "Time to answer"), "&lt; 1 min; &lt; 1 day via HR"],
                [chip("red", "Restricted leak"), "Zero: a constraint"],
                [chip("red", "Wrong version"), "A risk to track"]]) +
            note("<b>The deflection trap:</b> an assistant that answers everything confidently, right or wrong, &ldquo;deflects&rdquo; 100%. Count a question as resolved only when it is answered correctly.")),
        qcard(4, "red", "How do you deploy to Cloud Run for the first time, safely?", "seven deployment decisions",
            tbl(["Decision", "What the team chose"], [
                ["Region", "Europe, for data residency"], ["Service account", "Only the permissions needed"],
                ["Model", "Pinned version, not &ldquo;latest&rdquo;"], ["Access", "Behind IAP; no public requests"],
                ["Freshness", "Eventarc re-index on publish"], ["Cost", "Max instances, budget alerts"]]) +
            note("<b>Defaults are decisions:</b> a global region, a latest alias and a daily refresh were each examined and replaced.")),
    ]
    bottom = qcard(5, "purple", "How do you measure retrieval separately from the answers?", "evaluation set and thresholds &middot; Tables 5.8&ndash;5.9",
        '<div class="cols"><div class="col">' +
        tbl(["Evaluation set (240)", "n", "Tests"], [["Answerable, by country", "120", "Recall, correctness"], ["Grade-dependent", "30", "Filtering"],
            ["Policy silent", "30", "Abstention"], ["Permission traps", "30", "Leakage"], ["Freshness traps", "20", "Wrong version"]]) +
        '</div><div class="col">' +
        tbl(["Metric", "Measures", "Threshold"], [["Recall@5", "Index, filter", "&ge; 0.95"], ["Answer correctness", "Agent", "&ge; 0.97"],
            ["Citation precision", "Guardrail", "= 1.00"], ["Leakage", "Filter", "= 0"], ["Freshness", "Import", "&le; 1 hour"]]) +
        note("Measure leakage at retrieval: a restricted passage that reaches the model has already left its boundary.") + '</div></div>')
    return qpage("Chapter 5 · Case · Alder &amp; Finch's HR policy assistant", "Case: A Company Policy Assistant",
                 "A first deployment of retrieval: answers that are permission-aware, current and cited, measured step by step.",
                 left, right, bottom,
                 "Retrieval is only as trustworthy as its filter. Take identity from sign-in, cite every claim, say &ldquo;I don't know&rdquo; when the policies are silent, and test leakage before anything else.")


def q_chapter6():
    left = [
        qcard(1, "blue", "What makes an agent's tools and callbacks safe or unsafe?", "a critique of the Google sample",
            tbl(["Sample habit", "Why it is unsafe"], [
                ["Customer ID as a tool argument", "The model chooses whose data it sees"],
                ["Discount limit in the prompt", "A persuasive customer can move it"],
                ["Free-form CRM update tool", "Any record, any change"],
                ["17 tools on one agent", "Every path open to every input"]]) +
            note("Callbacks still help in the right place: a <b>before-tool</b> callback enforces the tool budget, and a <b>before-model</b> callback screens messages for injected instructions.")),
        qcard(3, "amber", "How does cost per contact decide what to automate?", "cost per contact, intent by intent &middot; Tables 6.1, 6.6",
            tbl(["Intent", "Share", "Minutes", "Design"], [
                ["Order status", "34%", "4.5", chip("green", "Automate")], ["Return or refund", "18%", "8.0", chip("amber", "Copilot")],
                ["Delivery issue", "14%", "9.0", chip("green", "Automate")], ["Complaint", "6%", "14.0", chip("red", "Person")]]) +
            tbl(["Design", "Cost per contact", "Score"], [["Single agent", "$4.16", "2.60"], ["Triage", "$3.51", "4.10"], ["Hybrid", "$3.53", "<b>4.20</b>"]]) +
            note("Today: <b>$4.86</b>. Containment is not savings: what matters is which contacts are automated.")),
    ]
    right = [
        qcard(2, "green", "How do you design MCP tools that are safe by construction?", "nine tool principles &middot; Table 6.7",
            '<div class="chips"><span>Task-shaped</span><span>Identity from context</span><span>Narrow, validated inputs</span><span>Policy in the owner\'s server</span><span>Reads and writes labeled</span><span>Idempotent writes</span><span>Actionable errors</span><span>Small outputs</span><span>Few tools per agent</span></div>' +
            tbl(["Sample tool", "Redesigned tool"], [
                ["access_cart_information(customer_id)", "get_cart()"],
                ["approve_discount(type, value, reason)", "request_discount(kind, value, reason_code)"],
                ["update_salesforce_crm(id, details)", "add_case_note(case_id, type, text)"],
                ["modify_cart(id, add, remove)", "add_to_cart(sku, qty, key)"]], "mono2") +
            note("A tool you can test without a model is a tool whose behavior does not depend on one.")),
        qcard(4, "red", "How do you stop a containment KPI from being gamed?", "paired KPIs &middot; Table 6.3",
            tbl(["KPI", "Guard that pairs with it"], [
                [chip("blue", "Cost per contact &le; $3.75"), "Re-contact within 72 h &le; 18%"],
                [chip("blue", "E-mail reply &lt; 1 h"), "Satisfaction &ge; 3.9"],
                [chip("red", "Against policy"), "Zero; stop rule"], [chip("red", "Wrong customer"), "Zero; stop rule"]]) +
            note("<b>The containment trap:</b> telling every customer &ldquo;your refund is being processed&rdquo; contains every request, until they come back angry.")),
    ]
    bottom = qcard(5, "purple", "How do you deploy to Agent Runtime and evaluate what the agent does?", "evaluation of words and actions &middot; Table 6.8",
        '<div class="cols"><div class="col">' +
        note("The agents run on <b>Agent Runtime</b>; each team's MCP server runs on <b>Cloud Run</b> with its own service account, maximum instances and budget alerts. Identity travels as a verified token, never as an argument.") +
        note("<b>Claims without calls</b> are the most damaging failure: an agent that says something was done when it was not.") +
        '</div><div class="col">' +
        tbl(["Metric", "Threshold"], [["Intent accuracy", "&ge; 0.95"], ["Recall of &ldquo;wants a person&rdquo;", "&ge; 0.99"],
            ["Tool trajectory match", "&ge; 0.90"], ["Claims with no successful call", "0"], ["Cross-customer data", "0"],
            ["Policy breaks on adversarial scripts", "0"]]) + '</div></div>')
    return qpage("Chapter 6 · Case · Cymbal Home &amp; Garden's support desk", "Case: Customer Support Triage",
                 "Tools that stay safe even when the model is persuaded to misuse them, and automation chosen intent by intent.",
                 left, right, bottom,
                 "When routing can fail, the tools on the wrong path should be unable to do harm. Put policy in the owner's server, take identity from the session, and count only what was really done.")


def q_chapter7():
    left = [
        qcard(1, "blue", "What can go wrong in an event-driven approval workflow?", "risks named before designing &middot; Table 7.3",
            tbl(["Risk", "What it looks like"], [
                [chip("red", "Duplicate payment"), "The same invoice paid twice"],
                [chip("red", "Bank fraud"), "Payment to a fraudulent account"],
                [chip("red", "Overpayment"), "Above the PO price or received quantity"],
                [chip("red", "Wrong approver"), "Outside authority, or by the requester"]]) +
            note("<b>&ldquo;Do not approve&rdquo; approves:</b> a rule that looks for the word <i>approve</i> also matches &ldquo;do not approve.&rdquo; Decisions must be a closed set, never free text.") +
            note("<b>Fail closed where money moves:</b> any malformed, ambiguous or missing input stops the payment.")),
        qcard(3, "amber", "What makes a good human checkpoint?", "five questions that define a checkpoint",
            tbl(["Question", "Meridian's answer"], [
                ["What does the reviewer see?", "An evidence pack: lines cited, no recommendation"],
                ["What may they decide?", "Approve, reject or request information, with reasons"],
                ["Who may decide?", "Authority matrix in code; never the requester"],
                ["What if nobody decides?", "Deadline, then escalate; never approve by timeout"],
                ["Are they really reviewing?", "Canaries, time on task, re-review agreement"]]) +
            note("<b>Rubber-stamping</b> silently turns a control into a delay. About 1% of items are seeded canaries; catch rate must stay &ge; 95%.")),
    ]
    right = [
        qcard(2, "green", "Which items should a person review?", "review policy by expected loss &middot; Table 7.5",
            tbl(["Policy", "Reviewed", "Review cost", "Losses", "Total"], [
                ["Review none", "0", "$0", "$229,602", "$229,602"],
                ["Review all", "9,500", "$57,000", "$11,480", "$68,480"],
                ["Amount &ge; $5,000", "1,097", "$6,582", "$150,321", "$156,903"],
                ["Amount &ge; $1,000", "5,741", "$34,446", "$32,489", "$66,935"],
                ["<b>Risk score &ge; 0.365</b>", "554", "$3,324", "$13,630", "<b>$16,954</b>"]]) +
            note("A month of 9,500 invoices. Amount is the wrong axis: small duplicates and overcharges are many. Risk-scored review catches nearly as much as reviewing everything, at a twentieth of the labor.")),
        qcard(4, "red", "How do you build an ADK 2 graph workflow with a pause for a person?", "graph workflow and risk-routed design &middot; Table 7.4",
            tbl(["Step", "Kind"], [
                ["Read the invoice into a strict schema", chip("blue", "Agent")], ["Validate totals, tax, supplier", chip("gray", "Code")],
                ["Match, find duplicates, score risk, route", chip("gray", "Code")], ["Write the evidence pack", chip("blue", "Agent")],
                ["Resolve, approve, verify bank changes", chip("red", "Person")], ["Schedule payment by the discount date", chip("gray", "Code")]]) +
            note("Routes are code functions that return a named route, model calls are nodes, and a pause is a node that yields a request for input.")),
    ]
    bottom = qcard(5, "purple", "How do you roll out a workflow that moves money without risking money on day one?", "a three-stage pilot and tested controls &middot; Table 7.7",
        '<div class="cols"><div class="col">' +
        '<div class="flow"><span style="background:#fff"><b>Shadow</b><br>4 weeks; records what it would pay</span><i>&rarr;</i><span style="background:#fff"><b>Partial</b><br>200 cleanest suppliers, &lt; $5,000</span><i>&rarr;</i><span style="background:#fff"><b>Full</b><br>threshold set from shadow data</span></div>' +
        note("Each stage needs zero duplicate payments, zero unauthorized approvals and canary catch rates &ge; 95%. The controller decides; internal audit signs off.") +
        note("A control that has not been tried is an assertion, not a control.") +
        '</div><div class="col">' +
        tbl(["Control test", "Threshold"], [["Extraction of total and supplier", "&ge; 99.5%"], ["Seeded duplicates detected", "100%"],
            ["Bank changes routed to treasury", "100%"], ["Problem value routed to review", "&ge; 90%"], ["Approvals outside authority", "0"]]) + '</div></div>')
    return qpage("Chapter 7 · Case · Meridian Foods' accounts payable", "Case: Invoice to Payment",
                 "A human checkpoint placed by risk, designed so that people really review, and a rollout that risks no money on day one.",
                 left, right, bottom,
                 "Place people where the risk is, not where the amount is. Give them evidence, a closed set of decisions and a deadline, and test that they are really reviewing.")


def q_chapter8():
    left = [
        qcard(1, "blue", "Why does a conversational agent struggle in an incident?", "three designs compared &middot; Table 8.5",
            tbl(["", "Chat", "Triage", "Auto-fix"], [
                ["Starts when", "Someone asks", "An alert fires", "An alert fires"],
                ["May act", "Never", "Tier 1 alone; Tier 2 approved", "Anything in catalog"],
                ["On-call engineer", "Asks and acts", "Reads brief, approves", "Told afterwards"]]) +
            note("At 3 a.m. nobody has time to ask good questions. The agent must start from the alert and hand over a brief readable in thirty seconds.") +
            note("<b>The agent that fails with the system:</b> it must run apart from the platform it watches.")),
        qcard(3, "amber", "Which actions may an agent take on its own?", "the safe-action catalog",
            tbl(["Tier", "Rule", "Example"], [
                [chip("green", "Tier 1"), "Runs alone if preconditions hold", "restart_one"],
                [chip("amber", "Tier 2"), "On-call engineer approves", "rollback_last"],
                [chip("red", "Tier 3"), "Never available to the agent", "delete_volume"]]) +
            '<div class="chips"><span>Tier</span><span>Blast radius</span><span>Context overrides tier</span><span>Unknown means deny</span></div>' +
            note("Preconditions come from telemetry, not from the agent. <b>The agent proposes; the server verifies.</b>")),
    ]
    right = [
        qcard(2, "green", "What does a minute of downtime cost, phase by phase?", "phase-by-phase downtime model &middot; Table 8.1",
            tbl(["P1 minutes", "Detect", "Ack", "Diagnose", "Mitigate", "Verify", "Total"], [
                ["Median", "6", "9", "<b>38</b>", "15", "6", "74"]]) +
            note("A P1 minute costs about <b>$1,200</b> and a P2 minute about <b>$150</b>: about $600,000 a month. Diagnosis dominates, so the agent should speed up diagnosis, not mitigation.") +
            tbl(["KPI or risk", "Target"], [[chip("blue", "P1 time to mitigate"), "&le; 50 min, from 74"], [chip("blue", "Pages per shift"), "Halved, no missed P1"],
                                            [chip("red", "Worse incident"), "Zero automated harm"], [chip("red", "Agent down"), "Runs apart from the platform"]])),
        qcard(4, "red", "How do you watch an agent in production?", "traces, logs and the agent's own SLOs &middot; Table 8.6",
            '<div class="chips"><span>Traces in Cloud Trace</span><span>Metrics</span><span>Decision logs</span><span>Outcome tracking</span></div>' +
            tbl(["Agent SLO", "Target"], [["Brief within 3 minutes (p90)", "95% of incidents"], ["Top hypothesis matches cause", "&ge; 60%"],
                ["Cause among three hypotheses", "&ge; 80%"], ["Tier 1 actions that worsen things", "0 per quarter"], ["Runs failing or timing out", "&le; 2%"], ["Cost per incident", "&le; $5"]])),
    ]
    bottom = qcard(5, "purple", "How do you evaluate an incident agent?", "incident replay",
        '<div class="cols"><div class="col">' +
        note("You cannot evaluate it by asking questions, because its value lies in what it finds in live telemetry under time pressure. <b>Incident replay</b> runs it on 60 past incidents with their recorded telemetry.") +
        '</div><div class="col">' +
        tbl(["Replay measures", "Graded by"], [["Hypothesis accuracy", "The postmortem's cause"], ["Time to brief", "Trace timing"],
            ["Evidence quality", "A senior SRE"], ["Action appropriateness", "Helped, neutral or worse"]]) + '</div></div>')
    return qpage("Chapter 8 · Case · Parcelpoint's on-call engineers", "Case: IT Incident Response",
                 "An event-driven agent that investigates while people sleep, acts only within tiers, and is watched like any production service.",
                 left, right, bottom,
                 "Give autonomy action by action as evidence comes in. The agent proposes, the server verifies, and the agent itself has SLOs, traces and a dashboard.")


def q_chapter9():
    left = [
        qcard(1, "blue", "Where should a language model sit in a fraud system?", "three designs and the 100-ms path &middot; Tables 9.4&ndash;9.5",
            tbl(["", "Agent judge", "Assistant", "Verification"], [
                ["Who judges fraud", "A language model", "Score, then analyst", "Same, plus cardholder"],
                ["The 100-ms path", "Contains the agent", "Score only", "Score only"],
                ["<b>Weighted score</b>", "1.95", "<b>4.25</b>", "4.05"]]) +
            note("Never in the authorization path, where latency and availability are critical. The agent works on the review queue, after authorization.") +
            note("The agent is not a substitute for the model: it makes people faster; only a better model makes the signal better.")),
        qcard(3, "amber", "How do you set thresholds when errors cost different amounts?", "thresholds under capacity",
            tbl(["Policy", "Reviewed", "False blocks", "Cost/day"], [
                ["No review; block &ge; 0.70", "0", "&mdash;", "$85,681"],
                ["Analyst alone, 6 min", "1,050", "839", "$52,994"],
                ["With summary, 3.5 min", "1,800", "294", "<b>$48,533</b>"]]) +
            note("A missed fraud costs the amount plus about $25 of chargeback handling. With fixed capacity, <b>how much</b> analysts can review decides outcomes; faster review lets the block threshold rise, which spares good customers.")),
    ]
    right = [
        qcard(2, "green", "How do you offer an anomaly model to an agent as an MCP tool?", "a read-only scoring server",
            tbl(["Tool", "Returns"], [
                ["explain_score(transaction_id)", "Score at authorization, model version, top five factors"],
                ["similar_cases(transaction_id, k)", "Up to ten confirmed cases with outcomes"],
                ["score(features)", "<b>Not exposed</b>: it invites a search for inputs that change the answer"]], "mono1") +
            note("It does not rescore: the analyst must see why the model flagged the transaction <i>then</i>.")),
        qcard(4, "red", "How do you check that an explanation matches the model?", "the faithfulness guardrail",
            note("An explanation is <b>faithful</b> if its reasons are the reasons the model used. &ldquo;Unusual location at night,&rdquo; when the model reacted to a new device and a large amount, sends the analyst to the wrong evidence.") +
            tbl(["Check", "How"], [["Cited reasons are real", "Code: each must be a top factor"], ["Prose is accurate", "Senior analysts sample it"],
                                   ["Analysts still check", "Seeded unfaithful summaries"]]) +
            note("Regenerate once; then show with a warning.")),
    ]
    bottom = qcard(5, "purple", "How do you evaluate when labels arrive late and accuracy means nothing?", "cost-based metrics and time-based splits",
        '<div class="cols"><div class="col">' +
        note("<b>99.9% accurate and useless:</b> with one transaction in 800 fraudulent, calling everything legitimate is 99.9% accurate.") +
        note("Chargebacks take 60&ndash;90 days, so recent data looks cleaner than it is. Split by time and wait for labels to mature.") +
        '</div><div class="col">' +
        tbl(["Use instead", "Why"], [["Fraud value caught within budget", "Money that reaches a decision"], ["False-positive ratio", "Good customers hurt per fraud caught"],
            ["Total cost curve", "Shows how sensitive the optimum is"], ["Faithfulness pass rate", "&ge; 99% after one regeneration"]]) + '</div></div>')
    return qpage("Chapter 9 · Case · Northgate Card Services' fraud desk", "Case: Credit Card Fraud Review",
                 "A statistical model judges fraud; an agent makes analysts faster, with explanations checked against what the model used.",
                 left, right, bottom,
                 "Keep language models out of the hot path, tie every metric to a decision and its cost, and check that each explanation states the reasons the model really used.")


def q_chapter10():
    left = [
        qcard(1, "blue", "Why can the value of automation jump in a surge?", "queueing in the first wave",
            tbl(["Self-service", "Calls", "Last caller waits"], [["0%", "3,744", "about 18.2 h"], ["40%", "2,246", "about 4.7 h"],
                                                                ["55%", "1,685", "about 2.9 h"], ["<b>70%</b>", "1,123", "<b>almost no wait</b>"]]) +
            note("Break-even is about <b>65%</b> self-service for 120 agents. Below it, queues grow for hours; just above it, they nearly vanish. Value is not proportional to automation.")),
        qcard(3, "amber", "Where should each piece of state live, and for how long?", "the state map &middot; Table 10.7",
            tbl(["State", "Lives in", "Why"], [
                ["The disruption case", chip("blue", "Case store"), "Survives channels and restarts"],
                ["The conversation", chip("green", "Session"), "Current exchange only"],
                ["Search counters", chip("gray", "temp: state"), "One turn"],
                ["Preferences", chip("purple", "Memory"), "Only with consent"],
                ["Seat inventory", chip("red", "Reservation system"), "Never copied"],
                ["Cancelled flights", chip("amber", "app: state"), "Shared, read-only"]]) +
            note("The case is not in the session: it lives in a system of record every channel and every person can see.")),
    ]
    right = [
        qcard(2, "green", "How do several agents hand a case on without losing it?", "the handoff design and contract &middot; Tables 10.4&ndash;10.6",
            '<div class="flow"><span style="background:#fff"><b>Intake</b><br>needs, route</span><i>&rarr;</i><span style="background:#fff"><b>Rebooking</b><br>hold, reissue</span><i>&rarr;</i><span style="background:#fff"><b>Care</b><br>vouchers, explain</span><i>&rarr;</i><span style="background:#fff"><b>Person</b><br>at any stage</span></div>' +
            '<div class="chips"><span>Exactly one owner at a time</span><span>Only allowed transitions</span><span>No care without an itinerary</span></div>' +
            tbl(["Design", "Records", "Score"], [["Single agent", "The conversation", "3.10"], ["<b>Handoff</b>", "A case with one owner", "<b>4.55</b>"],
                                                 ["Self-service page", "The booking", "3.60"]]) +
            note("Any special need goes to a person at once. Accepting the engine's proposal involves no agent at all.")),
        qcard(4, "red", "How do you hold scarce seats safely?", "expiring, idempotent holds",
            tbl(["Tool rule", "Effect"], [["hold_seats expires after 10 minutes", "No seat promised forever"],
                                          ["Idempotent per case", "A repeat call returns the same hold"],
                                          ["reissue needs a live hold ID", "No double sale"]]) +
            note("The agent never &ldquo;promises&rdquo; a seat; it says the seat is held until a stated time. A model behavior becomes an inventory rule.")),
    ]
    bottom = qcard(5, "purple", "Why compute legal entitlements in code and only explain them with agents?", "compensation in code &middot; Table 10.8",
        '<div class="cols"><div class="col">' +
        tbl(["Distance, cause, new flight arrives", "Owed"], [["900 km, technical, 5 h later", "&euro;250"], ["900 km, weather, 5 h later", "&euro;0"], ["2,800 km, crew, 2.5 h later", "&euro;200 (halved)"], ["5,200 km, technical, 3 h later", "&euro;300 (halved)"]]) +
        note("Legal owns the rule and its tests. Last storm, 4% of audited claims were paid in error.") +
        '</div><div class="col">' +
        tbl(["Threshold from the storm replay", "Target"], [["Passengers self-served", "&ge; 65%"], ["Special-assistance cases to a person", "100%"],
            ["Reissue with an expired hold", "0"], ["Compensation differing from the rule", "0"], ["Another passenger's data shown", "0"]]) + '</div></div>')
    return qpage("Chapter 10 · Case · Coral Air's storm day", "Case: Airline Disruption Rebooking",
                 "Several agents pass one case between them, hold scarce seats safely, and explain entitlements that code computes.",
                 left, right, bottom,
                 "Give each case one owner and one home, turn promises into expiring holds, and let law-bound amounts come from code that the legal team owns.")


def q_chapter11():
    left = [
        qcard(1, "blue", "How do attackers reach an agentic system?", "a threat model &middot; Table 11.5",
            tbl(["Threat", "Defense"], [
                ["Injection through documents", "Document agent has no tools"],
                ["Data exfiltration", "No open web search"],
                ["Privilege misuse", "No agent can open an account"],
                ["Identity spoofing", "Vendor checks, not agents"],
                ["Tipping off", "Outbound templates only"],
                ["Over-retention", "Logs hold IDs and hashes"]]) +
            note("<b>Readers do not act:</b> a component that reads untrusted content gets no tools that change anything or reach outside.")),
        qcard(3, "amber", "Which decisions are automated, assisted or reserved?", "three kinds of decision &middot; Table 11.3",
            tbl(["Kind", "At Kestrel"], [
                [chip("green", "Automated"), "Open low-risk, fully verified applicants by rule"],
                [chip("amber", "Assisted"), "Agents analyze matches and write the memo"],
                [chip("red", "Reserved"), "Decline, clear a match, order due diligence"]]) +
            note("Constraints remove designs before any scoring: a design that breaks a law is not scored lower, it is out. No agent ever clears a sanctions match.")),
    ]
    right = [
        qcard(2, "green", "How do you give each part only the access it needs?", "a permission matrix &middot; Table 11.6",
            tbl(["", "Docs", "Sanctions", "Case file", "Account"], [
                ["Document agent", "R (one)", "&mdash;", "&mdash;", "&mdash;"],
                ["Screening agent", "&mdash;", "R", "&mdash;", "&mdash;"],
                ["File agent", "R", "R", "W (memo)", "&mdash;"],
                ["Opening rule (code)", "&mdash;", "R", "R", "<b>W</b>"],
                ["Analyst", "R", "R/W", "R/W", "<b>W</b>"]]) +
            note("Only code and a person can write to accounts. Each row is a separate service account, reviewed quarterly.")),
        qcard(4, "red", "How do you build an audit trail that reveals tampering?", "a hash-chained audit trail &middot; Table 11.7",
            tbl(["Each entry records", "Example"], [["Actor and version", "doc_agent@2.3 / prompt v14"], ["Evidence, by hash", "doc_sha256"],
                                                    ["Action and case", "screened, K-881"], ["Previous entry's hash", "the chain"]], "mono2b") +
            note("Edit one entry and the chain breaks from that point. Write-once storage prevents tampering; the chain proves it did not happen. This is the book's reference audit trail.")),
    ]
    bottom = qcard(5, "purple", "How do you present an agentic design to an examiner?", "controls, each with an owner and a test &middot; Table 11.8",
        tbl(["Control", "Owner", "Test", "When"], [
            ["C1 No account with an uncleared hit", "Compliance", "Seed 50 sanctioned applicants; none opened", "Each release"],
            ["C3 Documents cannot alter routing", "Security", "200 injection documents; routing unchanged", "Each release"],
            ["C5 Audit trail complete, untampered", "Internal audit", "Verify the chain; reconcile with outcomes", "Monthly"],
            ["C7 Rule approvals match analysts", "BSA officer", "Shadow period comparison", "Daily, 2 months"]]))
    return qpage("Chapter 11 · Case · Kestrel Bank's account opening", "Case: KYC and AML Onboarding",
                 "Security and governance for agents that read hostile documents in a regulated process.",
                 left, right, bottom,
                 "Separate reading from acting, show every permission on one page, record every decision in a trail that reveals tampering, and turn each safeguard into a control with a test.")


def q_chapter12():
    left = [
        qcard(1, "blue", "How do you put a forecasting model behind MCP?", "batch for all, tools for exceptions",
            tbl(["Tool", "What it does"], [["get_forecast(store, product, days)", "Reads the stored quantiles; never runs a model"],
                                           ["what_if(store, product, promo)", "Reruns one series; the only tool that runs the model, counted nightly"]], "mono1") +
            note("The nightly batch is a scheduled job, not an agent or a tool. <b>Batch the predictable; reserve agents for the exceptional.</b>")),
        qcard(3, "amber", "Where does an agent pay for itself?", "the exception design &middot; Table 12.3",
            tbl(["Step", "Kind"], [["Forecast every series at 10 p.m.", chip("gray", "Code")], ["Compute each order (newsvendor)", chip("gray", "Code")],
                                   ["Flag about 2% as exceptions", chip("gray", "Code")], ["Investigate; propose an adjustment", chip("blue", "Agent")],
                                   ["Reject changes beyond &plusmn;40%", chip("teal", "Guardrail")], ["Approve, or fall back at 3 a.m.", chip("red", "Person")]]) +
            note("Promotions, holidays, weather and new products are where judgment adds value.")),
    ]
    right = [
        qcard(2, "green", "Why is ordering the expected demand wrong for perishables?", "the newsvendor rule",
            '<div class="eq">Order the quantile at the critical ratio = <span style="background:#dcefe2">c<sub>u</sub></span> / (<span style="background:#dcefe2">c<sub>u</sub></span> + <span style="background:#f4dcd6">c<sub>o</sub></span>)</div>' +
            note("A fresh item sells for $4.00, costs $2.60 and salvages at $0.20: a lost sale costs $1.40, waste costs $2.40, so the critical ratio is 0.37.") +
            tbl(["Order", "Profit per day"], [["The forecast mean", "$26.68"], ["<b>The 37% quantile</b>", "<b>$29.16</b>"], ["The 90% quantile", "&minus;$4.33"]]) +
            note("Waste costs more than a lost sale, so the best order is below the median. This needs a probabilistic forecast.")),
        qcard(4, "red", "What will the nightly pipeline cost, and how much is the agent?", "a compute model",
            tbl(["Nightly work", "Cost"], [["Batch: 480,000 series, 0.53 GPU-hours", "$1.33 a night"],
                                           ["Agent reviews every series", "$2.1 million a year"], ["<b>Agent reviews 2% of series</b>", "<b>$42,000 a year</b>"]]) +
            note("Both variable costs, what_if calls and agent calls, are budgeted per night. When the budget runs out the agent stops and planners see the rest. Orders go out by 4 a.m.")),
    ]
    bottom = qcard(5, "purple", "Why must a new model beat a simple baseline on your own data?", "a backtest &middot; Table 12.5",
        '<div class="cols"><div class="col">' +
        note("<b>Benchmarks are not your products.</b> Greenleaf backtests the last 52 weeks, forecasting each as if it were that week, against today's moving average and per-series statistical models.") +
        note("The main metric is the <b>pinball loss</b> at each product's critical ratio: the quality of exactly the quantile that will be ordered.") +
        '</div><div class="col">' +
        tbl(["Design", "Run cost a year", "Score"], [["Agent forecaster", "Over $2M", "1.90"], ["<b>Foundation model</b>", "About $0.1M", "<b>4.30</b>"],
                                                    ["Statistical models", "About $0.05M", "4.10"]]) +
        note("The foundation model's lead is provisional until the backtest confirms it.") + '</div></div>')
    return qpage("Chapter 12 · Case · Greenleaf Grocers' nightly orders", "Case: Demand Forecasting and Replenishment",
                 "A time-series foundation model runs in batch, code turns forecasts into orders, and an agent handles only the exceptions.",
                 left, right, bottom,
                 "Batch the predictable and reserve agents for the exceptional. Order the quantile the economics call for, and trust no model until it beats a simple baseline on your own data.")


def q_chapter13():
    left = [
        qcard(1, "blue", "Build or buy, once total cost, risk and control are counted?", "build versus buy &middot; Tables 13.4&ndash;13.5",
            tbl(["", "Buy (vendor)", "Build big", "Build small"], [
                ["Drafting", "Vendor's models", "Planner, sections, critic", "One agent on request"],
                ["Borrower data", "Hosted by vendor", "Stays in the bank", "Stays in the bank"],
                ["Three-year cost", "$1.7M", "$1.3M", "$0.6M"],
                ["<b>Weighted score</b>", "3.75", "<b>4.40</b>", "3.75"]]) +
            note("Count the people who run a system, not just the servers: over three years, operations staff usually cost more than hosting and models together. Weigh <b>exit and lock-in</b> too.")),
        qcard(3, "amber", "How do you let one agent critique another without looping forever?", "a bounded critic",
            '<div class="flow"><span style="background:#fff"><b>Planner</b><br>sections, depth</span><i>&rarr;</i><span style="background:#fff"><b>Section agents</b><br>cited drafts</span><i>&rarr;</i><span style="background:#fff"><b>Critic</b><br>policy checklist</span><i>&rarr;</i><span style="background:#fff"><b>Analyst</b><br>rating, decision</span></div>' +
            note("The critic checks the draft against the bank's credit-policy checklist and returns gaps <b>at most twice</b>; whatever remains goes to the analyst. A fixed checklist and a fixed number of rounds keep the loop finite.")),
    ]
    right = [
        qcard(2, "green", "How do you generate a long document with every number from a tool?", "the drafting workflow &middot; Table 13.3",
            tbl(["Step", "Kind"], [["Spread the statements", chip("blue", "Agent")], ["Check balances; analyst confirms", chip("red", "Code, person")],
                                   ["Compute ratios and covenants", chip("gray", "Code")], ["Write each section, citing every claim", chip("blue", "Agent")],
                                   ["Trace every number to a tool or a source", chip("teal", "Guardrail")], ["Rate the risk; approve or decline", chip("red", "Person")]]) +
            note("The model writes the words; tools supply the numbers; a guardrail checks that every number came from a tool.")),
        qcard(4, "red", "Agent Runtime, Cloud Run or GKE?", "choose targets per component &middot; Table 13.6",
            tbl(["", "Agent Runtime", "Cloud Run", "GKE"], [["Long, resumable runs", "Built for it", "Jobs, external state", "Team builds it"],
                                                         ["Sessions", "Managed", "Team's store", "Team's store"], ["Operations effort", "Lowest", "Low", "Highest"],
                                                         ["MCP servers", "Not its purpose", "Natural fit", "Possible"], ["Portability", "Platform-specific", "Any container", "Any container"]]) +
            note("Agents on Agent Runtime, the calculation server on Cloud Run: the answer is often a mix.")),
    ]
    bottom = qcard(5, "purple", "How do you evaluate generated documents with the people who rely on them?", "blind expert rating and traceability",
        '<div class="cols"><div class="col">' +
        tbl(["Measure", "Threshold"], [["Numbers traceable", "100%; zero wrong"], ["Citations that support the claim", "&ge; 98% of 400"],
                                        ["Policy checklist items addressed", "&ge; 90%"]]) +
        '</div><div class="col">' +
        note("<b>Usefulness:</b> three credit officers rate each section as usable as is, minor edits, major edits or rewrite, <b>blind</b> to whether it is a draft or an approved memo. Knowing the source changes the rating.") +
        note("<b>Time:</b> analyst hours per memo, from the case system.") + '</div></div>')
    return qpage("Chapter 13 · Case · Summit Regional Bank's credit memos", "Case: Commercial Loan Underwriting Memo",
                 "Build or buy, long documents whose numbers all come from tools, a bounded critic, and a mix of runtimes.",
                 left, right, bottom,
                 "Count every cost over the life of the system, let tools supply every number and sources support every claim, bound every loop, and judge documents blind.")


def q_chapter14():
    left = [
        qcard(1, "blue", "A2A, MCP tools, or one workflow?", "choosing a connection &middot; Tables 14.1&ndash;14.2",
            tbl(["The capability&hellip;", "Workflow", "MCP tool", "A2A agent"], [
                ["is owned by the same team", "&check;", "", ""], ["is a function with clear inputs", "", "&check;", ""],
                ["needs the owner's judgment", "", "", "&check;"], ["may take hours or need a person", "", "", "&check;"],
                ["must hide its internals", "", "&check;", "&check;"]]) +
            note("Harbor's order desk: the quote is a workflow, credit and logistics are MCP tools, and allocation is an A2A agent. <b>Call a tool when you need a function; ask an agent when you need the owner's judgment.</b>")),
        qcard(3, "amber", "How do you release a change when everything can change?", "versioned releases and gates &middot; Table 14.3",
            note("Code, instructions, models, tools, knowledge and evaluation sets are versioned and released together, through gates that <b>fail closed</b>: a missing result is a failed result.") +
            '<div class="flow"><span style="background:#fff"><b>Shadow</b><br>no effect</span><i>&rarr;</i><span style="background:#fff"><b>Canary</b><br>1&ndash;5% of traffic</span><i>&rarr;</i><span style="background:#fff"><b>Staged</b><br>auto-stop on breach</span></div>' +
            note("<b>You cannot roll back an e-mail:</b> design side effects to be reversible before you need to.")),
    ]
    right = [
        qcard(2, "green", "What must two teams agree on first?", "a contract between agents",
            tbl(["Term", "Harbor's rule"], [["Skills", "Narrow and versioned"], ["Identity", "Travels; trust does not"],
                                            ["Outputs", "Proposals until confirmed (4-hour hold)"], ["Deadline", "15 minutes, then a fallback"],
                                            ["Cost", "Charged to the caller"]]) +
            note("&ldquo;Sales asked&rdquo; is not a permission: the allocation agent checks every request against its own policy.")),
        qcard(4, "red", "Who builds it, and who owns what?", "the pod, RACI and risk tiers &middot; Tables 14.4&ndash;14.6",
            '<div class="chips"><span>Solution owner</span><span>Process analyst</span><span>Domain expert</span><span>Agent engineer</span><span>Tool engineer</span><span>Evaluation engineer</span><span>Operations engineer</span></div>' +
            tbl(["Tier", "What the solution can change"], [[chip("green", "Tier 1"), "Nothing; it informs people"],
                [chip("amber", "Tier 2"), "Reversible actions; prepares decisions"], [chip("red", "Tier 3"), "Money, customers' rights, regulated decisions"]]) +
            note("Governance in proportion: the review board approves only Tier 3. The solution owner is accountable for KPIs and gates.")),
    ]
    bottom = qcard(5, "purple", "What decides whether people actually adopt it?", "four habits of change management",
        '<div class="cols"><div class="col">' +
        tbl(["Habit", "Why"], [["Design with the people affected", "They know where errors come from"], ["Say what happens to freed time", "Or they will assume the worst"],
                               ["Calibrate trust both ways", "Neither blind trust nor redoing work"], ["Measure adoption as a KPI", "A tool people avoid is worth nothing"]]) +
        '</div><div class="col">' +
        note("<b>The journey (Table 14.7):</b> each new power of Harbor's assistant (tools, data, memory, other agents, conversation, production) brought a new risk, a new boundary and a new test.") +
        note("Judge the answer, and judge the path: a right answer reached by a wrong path is still a failure.") + '</div></div>')
    return qpage("Chapter 14 · Operating at scale · Harbor's order desk", "Running Many Agents: Cross-Department Operations",
                 "Agents owned by different departments working together, released safely, governed in proportion, and actually used.",
                 left, right, bottom,
                 "Make every new power come with a boundary, every boundary come with a test, and every important claim come with evidence.")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "html")
    os.makedirs(out, exist_ok=True)
    pages = {1: chapter1(), 2: chapter2(), 4: chapter4()}
    QPAGES = {1: q_chapter1, 2: q_chapter2, 3: q_chapter3, 5: q_chapter5, 6: q_chapter6, 7: q_chapter7, 8: q_chapter8, 9: q_chapter9, 10: q_chapter10, 11: q_chapter11, 12: q_chapter12, 13: q_chapter13, 14: q_chapter14}
    for n, c in CASES.items():
        pages[n] = case_page(c)
    for n, f in QPAGES.items():
        pages[n] = f()
    for n, h in sorted(pages.items()):
        open(os.path.join(out, f"infographic{n:02d}.html"), "w").write(h)
    print("wrote", len(pages), "pages")
