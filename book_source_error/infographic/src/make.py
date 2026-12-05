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
3: dict(kicker="Chapter 3 · Running example · Harbor product returns", title="The Designer's Toolkit",
  sub="A seven-step method that turns a business goal into a design decision you can defend, before any capability is added.",
  stats=[("1,100", "returns a month"), ("22 min", "of a representative's time per return"), ("3 days", "median wait for a return authorization"), ("6%", "of credits paid on out-of-warranty items")],
  questions=["What changes when an AI system can act, and not just answer?", "What are the seven steps from a business goal to a design decision?",
    "How do I write a design down so that everyone reads it the same way?", "Which two patterns recur, and which three traps should I avoid?",
    "How do I compare designs, find their weak points and record the decision?"],
  lessons=[("Capability creates obligations", "Once a system can act, every capability needs a boundary, a rule, a test and evidence."),
    ("Work from the business inward", "Start with the goal, the measures, the people and the systems, and choose technology last."),
    ("Ask four questions per step", "Is it judgment or a rule? What must be known? Which systems? Who must decide?"),
    ("Write it as a design table", "For each step, record who or what does it, what it may use and why it is there."),
    ("Score with business weights", "Compare designs on eight fixed criteria, and check how sensitive the winner is to the weights."),
    ("Walk the failures", "Look at tools, data and people as well as models, and record the decision and what would reverse it.")],
  key="A good failure walk-through looks at tools, data and people, not only at models. In Harbor's returns design, both changes it led to came from rules and data.",
  side_title="Practice · Your own process", side_text="Apply the seven steps to the process you broke down in Chapter 2, write two designs as design tables, and complete a trade-off table.",
  remember="Every action needs a chain of responsibility: a boundary that limits it, a rule for when it may be used, a test that the rule holds, and evidence that the test was passed."),
4: dict(kicker="Chapter 4 · Running example · Harbor's pricing desk", title="The Business of AI Solutions",
  sub="What the vice president actually read: one page that says what will change, what it is worth, what could go wrong and how to try it safely.",
  stats=[("26 h → 4 h", "target turnaround for a quote"), ("35 min", "of analyst time on each quote today"), ("18%", "of quotes need a manager's exception"), ("3 parts", "of a transaction's cost: machines, minutes and mistakes")],
  questions=["Where do the time, the money and the mistakes in today's process go?", "Who cares about this solution, and what does each of them need?",
    "How will we know whether the solution worked?", "What is it worth, and which assumption does the case rest on?",
    "Which mistakes hurt most, and how much protection does each deserve?", "How do we try it safely, and how do we ask the sponsor for a yes?"],
  lessons=[("Map the current process first", "Touch times, waits and error points per step are the baseline, and they cannot be measured afterward."),
    ("Name every stakeholder", "Sponsors, users, approvers and owners need different things, and each appears in the design."),
    ("Choose few, guarded KPIs", "Each KPI is business-facing, measured today, movable by the design and paired with a quality guard."),
    ("Lead with the floor case", "Build value from measured inputs, and use sensitivity to find the assumption that matters."),
    ("Price the mistakes", "Cost per transaction includes the expected cost of errors, and asymmetric errors change the threshold."),
    ("Pilot, then ask", "Agree on scope, a comparison group, go/no-go criteria, stop rules and one owner in advance.")],
  key="One transaction costs what the machines charge, plus the minutes that people spend on it, plus the mistakes it is expected to cause. The third part is the one most business cases forget.",
  side_title="Practice · Write the memo", side_text="Write the one-page memo for Harbor's straight-through returns design, with a floor case and an upside.",
  remember="Build the value case so that its conservative version rests only on measured inputs, and design the pilot to measure the largest assumption."),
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

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "html")
    os.makedirs(out, exist_ok=True)
    pages = {1: chapter1(), 2: chapter2()}
    for n, c in CASES.items():
        pages[n] = case_page(c)
    for n, h in sorted(pages.items()):
        open(os.path.join(out, f"infographic{n:02d}.html"), "w").write(h)
    print("wrote", len(pages), "pages")
