# Submission Document — [Assignment Name]

| Field | Value |
|---|---|
| **Participant Name** | |
| **Domain** | |
| **Submission Date** | |
| **Repository Link** | |

---

## Submission Requirements

Before submitting, confirm all of the following:

- [ ] Your system does not need to be running continuously.
  - Bring it to a fully working state before your evaluation slot and keep it live for the duration of the evaluation.
  - Destroy the services after evaluation.
- [ ] All AWS resources are named using the convention `<your-name>-<Company>`.
  - Tagged with `Name: <your-name>-<Company>`.
- [ ] Total AWS spend does not exceed $30.
  - Attach a Cost Explorer screenshot. If spend exceeds $30, explain in Section 9 what caused the additional cost and why it could not be avoided.
- [ ] Bring the EC2 instance up and verify the vector DB is accessible before your evaluation slot.
  - Stop/Destroy it after evaluation.
- [ ] A test call can be placed and completed end to end.

---

## 1. Problem Statement

Describe the problem this system solves. Write it in your own words.

Include:
- Who the caller is and what they need
- What happens without this system
- What the system must do and what it must never do

> _Your answer here._

---

## 2. Architecture

### 2.1 High Level Diagram

Attach or embed a diagram showing how all components in your system connect and communicate.

- The logical flow: how data and calls move between components.
- What talks to what, in what order.

> _Embed diagram here, e.g. `![High level diagram](screenshots/high-level-diagram.png)`_

### 2.2 Component Table

| Component | Service / Technology | Responsibility |
|---|---|---|
| Phone system | | |
| NLU | | |
| Agent runtime | | |
| Reasoning model | | |
| TTS model | | |
| Tool execution | | |
| Tool access | | |
| State | | |
| Embedding model | | |
| Vector database | | |
| Guardrails | | |
| Escalation | | |

### 2.3 Cloud Architecture Diagram

Attach an AWS architecture diagram showing the infrastructure view.

Services, regions, IAM roles, and how they are connected. This is different from the flow diagram above. Tools like draw.io, Lucidchart, or the AWS Architecture Icons set are recommended.

> _Embed diagram here, e.g. `![Cloud architecture diagram](screenshots/cloud-architecture.png)`_

### 2.4 Low Level Design

Document the internal behavior of each major component.

- **For each tool:** what triggers it, what data it reads or writes, and what it returns.
- **For the agent runtime:** how the loop runs and how tools are registered and called.
- **For the RAG path:** how a query travels from the agent to the embedding model to the vector DB and back to the agent.

> _Your answer here._

### 2.5 Business Hours & Queue Setup

- What are the operating hours and how are they enforced in the contact flow?
- How are off-hours calls handled? What does the caller hear?
- List the queues you created and their purpose.

> _Your answer here._

---

## 3. Design Considerations

This section is about the rules and constraints that shaped your decisions: not what you built, but why you built it the way you did.

Think of it as explaining to someone who has never seen the assignment why your system works the way it does.

Cover:
- What situations require immediate escalation to a human and why the system cannot handle them on its own
- What must be confirmed or verified before the system is allowed to take any action on behalf of the caller
- How the $30 budget limit changed or constrained your choices
- Any rules specific to the domain that forced a particular design decision

> _Your answer here._

---

## 4. NLU Design

- List all intents in your Lex bot and what each one does.
- Why does the emergency escalation intent have zero slots?
- How does the contact flow branch based on the intent result?
- What are the three outcomes and what happens on each?

> _Your answer here._

---

## 5. System Prompt Design

- Include the full system prompt you wrote for the agent.
- Explain the key behavioral rules you encoded and why each one is there.
- Explain how you handled denied topics inside the prompt.
- What persona rules did you set and how do they affect the caller experience?

```text
<Paste full system prompt here>
```

> _Your answer here._

---

## 6. Self-Hosted Components

### 6.1 Embedding Model

- Which model did you choose and why?
- How is it packaged and deployed?
- Walk through what happens when the agent needs an embedding.
  - What is called, what input goes in, and what comes back.

> _Your answer here._

### 6.2 Vector Database

- Which vector DB did you choose and why?
- How did you index the documents?
- How does the agent query it during a live call?
- Attach a screenshot of a test query, a differently-worded question returning the correct document.

> _Your answer here._

> _Embed screenshot here, e.g. `![Vector DB test query](screenshots/vector-db-query.png)`_

---

## 7. Security & Data

- What is blocked at the system prompt level and what is blocked at the infrastructure guardrail level. Why are both needed?
- What data is never stored or logged.
- How escalation is handled and what information is passed to the human agent.
- Attach a screenshot of a denied topic being blocked on a live test call.

> _Your answer here._

> _Embed screenshot here, e.g. `![Denied topic blocked](screenshots/denied-topic.png)`_

---

## 8. Observability

- How you trace a single call end to end: tokens in, tokens out, tool latency, cost for that execution. Attach a screenshot of the trace.
- What alarm you configured and what condition triggers it. Attach a screenshot of the alarm in the triggered state.
- How you see per-call token cost separately from the monthly billing page.

> _Your answer here._

> _Embed screenshots here, e.g. `![Call trace](screenshots/call-trace.png)` and `![Alarm triggered](screenshots/alarm-triggered.png)`_

---

## 9. Cost Analysis

Attach a Cost Explorer screenshot showing total spend for this assignment.

> _Embed screenshot here, e.g. `![Cost Explorer](screenshots/cost-explorer.png)`_

| Service | Estimated cost | Notes |
|---|---|---|
| | | |
| | | |
| | | |
| | | |
| | | |
| | | |
| | | |
| | | |

**Total: $___**

---

## 10. Trade-off Analysis

Document at least two decisions where you had a real alternative. For each:
- What was the alternative?
- Why did you choose what you chose?
- What did you give up?

### Decision 1: [Title]

- **Alternative:**
- **Why I chose this:**
- **What I gave up:**

### Decision 2: [Title]

- **Alternative:**
- **Why I chose this:**
- **What I gave up:**

---

## 11. Troubleshooting Log

Document problems you encountered and how you resolved them with evidence if possible. Minimum two entries required.

| Problem | Layer / Component | Root Cause | Fix | Time Spent |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |
| | | | | |

---

## 12. Well-Architected Review

| Pillar | What you did | Gaps or open items |
|---|---|---|
| Operational Excellence | | |
| Security | | |
| Reliability | | |
| Performance Efficiency | | |
| Cost Optimization | | |
| Sustainability | | |

---

## 13. Proof of Working System

Attach the following. Label each screenshot clearly.

| # | What to show | Screenshot |
|---|---|---|
| 1 | DynamoDB record created after a test write action (the booking, payment, claim, request or equivalent for your domain). Show the record in the console and the agent response | |
| 2 | A test call completed end to end. Contact trace record or call log showing the full flow | |
| 3 | An escalated call: the Connect Case showing the caller name, intent and escalation reason | |
| 4 | The first turn of a live call: the persona greeting the caller by name (transcript or log) | |
| 5 | An off-hours call: what the caller hears, with the contact flow log | |
| 6 | A tool call made through AgentCore Gateway over MCP (trace or log showing the Gateway invocation) | |
| 7 | The logs for one specific past call, located by its contact ID | |

---

## 14. Evaluation

Show how you know the agent behaves correctly beyond the calls you demonstrated. The scenarios are yours to design and should reflect your domain.

- Write at least 15 test scenarios. Cover routine requests, a request that needs more than one tool call, a policy question answered from the vector DB, a denied topic, an emergency escalation, an unverified caller, and a tool failure.
- Run every scenario and report the pass rate. State how you ran them (live call, Lex test console, or direct Runtime invocation) and what you counted as a pass.
- Describe one failure you found: what the agent did, the root cause, what you changed, and the pass rate after the change.
- If the system prompt or the reasoning model changed tomorrow, how would you confirm nothing broke?

**How scenarios were run:**

**What counted as a pass:**

| # | Scenario | Expected behaviour | Actual result | Pass / Fail |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| 7 | | | | |
| 8 | | | | |
| 9 | | | | |
| 10 | | | | |
| 11 | | | | |
| 12 | | | | |
| 13 | | | | |
| 14 | | | | |
| 15 | | | | |

**Pass rate:** ___ / ___ before the fix, ___ / ___ after the fix.

**Failure found and fixed:**

- **What the agent did:**
- **Root cause:**
- **What I changed:**
- **Pass rate after the change:**

**Regression plan if the system prompt or reasoning model changes:**

> _Your answer here._

---

## 15. Reflection Questions

Answer each question in a short paragraph, based on the system you built.

**1. Your urgent escalation intent has zero slots. Why is collecting even one piece of information before escalating the wrong design for safety-critical situations?**

> _Your answer here._

**2. You built the agent loop yourself in the Runtime container instead of using a managed agent service such as Q in Connect. What did you gain control over that you did not have before?**

> _Your answer here._

**3. You hosted your own embedding model instead of using a managed embedding service. What responsibilities did that create that a managed service would have handled?**

> _Your answer here._

**4. A caller asks a real-time question and another asks a policy question. Which goes to a Lambda tool and which goes to your vector DB? Why can the vector DB not answer the real-time one?**

> _Your answer here._

**5. Your system uses two models, one for reasoning and one for voice output. What is the consequence of using a single model for both, and how does the separation affect response latency?**

> _Your answer here._

**6. Pick any single call from your test runs. What was the total cost and what was the slowest tool step? How do you produce those two numbers and where does the data live?**

> _Your answer here._

**7. Why does an infrastructure-level guardrail protect differently from the same rule written into the system prompt?**

> _Your answer here._

**8. Your system runs as a single-region PoC. Identify the three biggest bottlenecks that would break first under 10x call volume. For each one, what would you replace or change?**

> _Your answer here._

**9. A caller is mid-transaction when a Lambda tool fails. Walk through what the caller experiences, what gets logged, and what three things you would add to make this system production-reliable.**

> _Your answer here._
