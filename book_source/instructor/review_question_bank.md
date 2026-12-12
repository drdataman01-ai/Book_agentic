# Review question bank

*Designing Agentic AI Solutions* — all review questions, by chapter.

The printed book keeps four or five questions per chapter, chosen because they ask readers to apply or judge rather than recall. Every question, including the printed ones, is collected here for the AI companion and the instructor's guide. Each question is marked **In the book** or **Companion and instructor's guide**. Figure, table and equation numbers match the current edition.

In total there are 108 questions: 53 in the book and 55 for the companion and the instructor's guide.


## Chapter 1: From Building Agents to Designing Solutions

1. In your own words, what is the difference between building an agent and designing a solution? Both teams' agents could refund customers on their own. Why did Team B's design win funding? — *In the book*
2. What is a system of record? Why should an AI solution read facts from it rather than keep its own copy? — *Companion and instructor's guide*
3. Name the four things a language model cannot do on its own, and the building block that fills each gap. — *Companion and instructor's guide*
4. Define an agent as this book uses the term. Is a pipeline that always retrieves five documents and then asks a model to summarize them an agent? Explain. — *In the book*
5. State the principle of least sufficient autonomy. Give one situation where moving a step from a fixed workflow to a tool-using agent is justified, and say what evidence you would want first. — *In the book*
6. Name three stages of the production lifecycle that a demo usually skips, and say what can go wrong in production without each of them. — *In the book*

## Chapter 2: The Building Blocks: Code, RAG, Agents and MCP

1. Why is it a design error to place the $150 refund limit in a system prompt? What should the prompt say about the limit instead, and why does Team B's design enforce it in the returns server rather than in the agent? — *In the book*
2. Describe the two phases of a RAG component. Why does Cymbal not simply paste every policy document into every prompt? — *Companion and instructor's guide*
3. When is semantic retrieval the wrong way to obtain a fact? Give an example from a domain you know. — *In the book*
4. In the agent loop, who runs a tool: the model or the framework? Why does the answer matter for security? — *Companion and instructor's guide*
5. Explain the difference between a tool that reads and a tool that acts. Name the four protections that every action tool in this book carries, and say which of them would have stopped Team A's $389 refund. — *In the book*
6. What problem does MCP solve? Explain the roles of the host, the client and the server, using Cymbal's returns agent as the example. — *Companion and instructor's guide*
7. Distinguish MCP tools, resources and prompts. For each, give an example from Cymbal's returns desk that is not used in this chapter. — *Companion and instructor's guide*
8. In Cymbal's design, two groups of people remain in the loop for different reasons. Name them and their reasons. Why is no person needed for a $35 fee reversal? — *Companion and instructor's guide*
9. Using Table 2.7, explain why the model's cost is unlikely to decide Cymbal's business case, and name the two things that are more likely to. Why does the cost of errors weigh more heavily for an agent that moves money than for one that writes drafts? — *In the book*
10. Compare Agent Runtime and Cloud Run as deployment targets for a four-week pilot. Which would you choose for Cymbal, and why? — *In the book*
11. Two versions of Cymbal's returns agent issue the same correct $24 refund. The first starts the return through the `start_return` tool that the design table allows, which checks the policy in code. The second skips the policy check and writes the refund straight into the order-management database. Name two ways in which the second path could lead to a larger failure later, even though its answer was right. — *Companion and instructor's guide*
12. Why does the design method postpone the question “what should the agent do?” until step 3? — *Companion and instructor's guide*
13. Why does a design table list only the tools that a solution may use, rather than every tool that a server offers? — *Companion and instructor's guide*
14. Which of the eight checks does Team A's design from Chapter 1 fail? Give one sentence for each. — *Companion and instructor's guide*
15. At Cymbal, why is policy eligibility treated as a rule even though support agents got it wrong 2.2% of the time? — *Companion and instructor's guide*
16. When is an approval gate the wrong choice, and what would you use instead? — *Companion and instructor's guide*

## Chapter 3: The Business of AI Solutions

1. Why does Cymbal's process map change the designer's priorities, even though people's work takes only 8 minutes? — *Companion and instructor's guide*
2. Name the four stakeholder roles in Cymbal's case. Where does each of them appear in the design table? — *Companion and instructor's guide*
3. Give an example of an unpaired KPI for an AI solution and explain how the solution could improve it while making the business worse. — *In the book*
4. What is the difference between labor capacity and cash savings? What decision turns one into the other? — *Companion and instructor's guide*
5. In Cymbal's tornado analysis, why does model cost barely matter? Describe a business where it would dominate. — *In the book*
6. Explain Equation (3.3) in words. Why should the threshold for sending refunds to a specialist differ from the accuracy-maximizing threshold? — *In the book*
7. What is an error budget, and how does one become a go/no-go criterion? — *Companion and instructor's guide*
8. Why does the pilot need a comparison group? What could mislead Cymbal without one? — *In the book*
9. Why does the memo avoid words like **agent** and **MCP**? — *Companion and instructor's guide*
10. A pilot ends with mixed results: answer time and people's time pass, adoption reaches only 55%. What should the owner decide, and what information would help? — *In the book*
11. What is the difference between a constraint and a criterion, and why are constraints checked first? — *Companion and instructor's guide*
12. What is a reversal trigger, and why are reversal triggers especially important for AI systems? — *Companion and instructor's guide*
13. Using Listing 3.2, explain why operations staff usually dominate a three-year total cost of ownership, and at what volume the vendor platform costs more than every build except GKE. — *Companion and instructor's guide*
14. Name two things a vendor usually wins on and two that a build usually wins on, apart from cost. — *Companion and instructor's guide*
15. A system can be fully auditable and clearly owned and still be irresponsible. Explain how, and say which part of the responsibility check would catch the problem. — *In the book*

## Chapter 4: Case: Building Cymbal's Returns Desk

1. Why does removing `customer_id` from every tool's parameters make the design safer than checking it in a callback? — *In the book*
2. Steps 2 and 8 each make exactly one model call, while step 4 is an agent. What would be lost if step 4 also wrote the reply? — *In the book*
3. The writer never sees an amount, only placeholders. Which risk in Table 2.8 does this remove, and what does step 9 still have to check? — *In the book*
4. What does a scripted model let you test, and what can only an evaluation with real models tell you? — *In the book*
5. Explain the difference between the caller identity and the customer identity on a deployed tool call. What could go wrong if only one were checked? — *In the book*
6. What is an idempotency key, which failure does it prevent, and why does code rather than the model set it? — *Companion and instructor's guide*
7. Why does `decide_refund` live on the returns server, and what two separate measures keep the desk from using it? — *Companion and instructor's guide*
8. Why are `get_open_cases` and `record_case` MCP tools even though no model ever calls them? — *Companion and instructor's guide*
9. Step 9 already holds back replies that claim actions no tool performed. Why does the evaluation still run its own claims check? — *Companion and instructor's guide*
10. Trace the patio-set request through the ten rows of Table 2.8 and name the file that carries out each row. — *Companion and instructor's guide*

## Chapter 5: Case: A Company Policy Assistant

1. List the six open decisions in the sample. Which one removes the sample design from consideration, and why is it a constraint rather than a criterion? — *Companion and instructor's guide*
2. Why is the seven-day rule in the definition of “Resolved without HR” necessary? What failure would deflection alone hide? — *In the book*
3. Why does the grounded design filter before retrieval rather than check the answer after generation? — *In the book*
4. In Listing 5.4, what would go wrong if the employee's country were a parameter of `search_policies` chosen by the model? — *In the book*
5. The grounded design and the curated design nearly tie. Give the three questions used to settle the tie, and the answer to each. — *Companion and instructor's guide*
6. What does the citation guardrail check, and what does it not check? How does the decision record handle that gap? — *Companion and instructor's guide*
7. Explain why the evaluation measures leakage at retrieval. Use the demonstration output in your answer. — *Companion and instructor's guide*
8. Why is the model name pinned to a specific version in deployment? — *Companion and instructor's guide*
9. Most of the run cost is staff. What does that imply for how the team should present the cost to the sponsor? — *In the book*
10. Which stakeholder introduced a constraint on evaluation, and how did the design respond? — *Companion and instructor's guide*

## Chapter 6: Case: Invoice to Payment

1. List three strengths of the sample's design and explain why each one carries over to the risk-routed design. — *Companion and instructor's guide*
2. Why does “Do not approve” approve in the sample's free-text path? Rewrite the rule so that it fails closed. — *In the book*
3. Explain why amount thresholds are a poor review rule for invoices, using Table 6.5. — *In the book*
4. Why does the evidence pack describe what failed but not recommend a decision? — *Companion and instructor's guide*
5. What are canaries, and what do they measure that ordinary accuracy metrics cannot? — *Companion and instructor's guide*
6. Why are bank details never taken from an invoice? — *Companion and instructor's guide*
7. Why is there no “approve by timeout,” even when a discount deadline is near? — *In the book*
8. What does shadow mode measure, and what can it not measure? — *In the book*

## Chapter 7: Case: IT Incident Response

1. Why does the chat design save so little compared with the triage design? — *In the book*
2. Explain each of the four ideas in the authorization rule of Listing 7.2. — *Companion and instructor's guide*
3. Why are preconditions checked by the action server rather than reported by the agent? — *In the book*
4. What does it mean for an incident agent to be independent of what it observes, and how is that achieved? — *In the book*
5. Which agent SLO depends on information that arrives days after the incident, and why is it still essential? — *Companion and instructor's guide*
6. Explain incident replay. What can it not measure that game days can? — *Companion and instructor's guide*
7. Why does the decision record prefer the triage design although the auto-fix design has the higher expected saving? — *In the book*

## Chapter 8: Case: Credit Card Fraud Review

1. Why does the agent-judge design fail step 3 of the design method? — *In the book*
2. Why does `explain_score` return the score recorded at authorization rather than rescoring? — *Companion and instructor's guide*
3. Why is `score(features)` deliberately not exposed to the agent? — *Companion and instructor's guide*
4. Explain how faster reviews lead to fewer wrongly blocked customers in Listing 8.1's results. — *In the book*
5. What is a faithful explanation, and what does the guardrail in Listing 8.2 not check? — *Companion and instructor's guide*
6. Why must fraud evaluation use time-based splits and periods at least 90 days old? — *In the book*
7. What is automation bias, and how does the evaluation measure it? — *In the book*
8. Why are thresholds changed only after the controlled comparison? — *Companion and instructor's guide*
9. Why is the faithfulness checklist both the instruction for the rewrite and the rubric for the result, and why is the number of rounds limited? — *Companion and instructor's guide*

## Chapter 9: Case: Airline Disruption Rebooking

1. Explain why Coral Air's break-even self-service share is about 65%, and why 55% is still a bad day. — *In the book*
2. Why does the case live in a database rather than in the session? — *In the book*
3. What three rules does the handoff function enforce, and why are they in code? — *Companion and instructor's guide*
4. How do expiring, idempotent holds remove a risk that instructions alone could not? — *In the book*
5. What may the care agent say about compensation, and what may it not do? — *In the book*
6. What is the purpose of the chaos test, and what counts as passing it? — *Companion and instructor's guide*

## Chapter 10: Case: KYC and AML Onboarding

1. Why is giving the document agent no tools a stronger defense than instructing it to ignore embedded instructions? — *In the book*
2. Which three constraints remove the single-agent design before scoring? — *Companion and instructor's guide*
3. Read Table 10.6. Which component has the broadest automated write access, and why is that acceptable? — *In the book*
4. What does a hash chain add to write-once storage, and what does it not do? — *Companion and instructor's guide*
5. Why is the shadow-comparison control run before rule-based approval is switched on? — *In the book*
6. Why are expected-cost tables a poor fit for regulatory risk? — *In the book*

## Chapter 11: Case: Demand Forecasting and Replenishment

1. Why is the optimal order for the item in Listing 11.1 below median demand? — *In the book*
2. Why does the newsvendor rule require a probabilistic forecast? — *Companion and instructor's guide*
3. Why does `get_forecast` read stored results while `what_if` runs the model? — *In the book*
4. Explain why an agent reviewing every series is infeasible on both cost and latency. — *In the book*
5. What is pinball loss, and why is it the right main metric here? — *Companion and instructor's guide*
6. What fallback applies at each stage of the nightly timeline? — *In the book*

## Chapter 12: Running Many Agents: Cross-Department Operations

1. Why is allocation an A2A agent in Harbor's order desk while credit is an MCP tool? — *In the book*
2. What does “identity travels; trust does not” mean in practice? — *Companion and instructor's guide*
3. List the six things that must be versioned in an agent release. Which two did samples in this book get wrong? — *Companion and instructor's guide*
4. Why does the release gate treat a missing evaluation result as a failure? — *In the book*
5. Why is rollback harder for agents than for ordinary services? — *In the book*
6. What determines a solution's risk tier, and how does the design table help? — *Companion and instructor's guide*
7. Why is retiring an unsuccessful solution a sign of a healthy portfolio? — *In the book*
8. Give two signs in data that people over-trust a system, and two that they under-trust it. — *In the book*
9. What four rules give long-running work its shape, and how do they affect where the work runs? — *Companion and instructor's guide*
