# KEYSAI test questions

These are the caller lines for the 15 scenarios in `test-scenarios.json`. Use them on a phone call to the Connect number, or send them as text to the Lex bot.

## Before you start

1. Start the vector DB instance and check that the documents are indexed: `python scripts/post_deploy.py --only index`
2. Reseed the tables: `python data/seed_data.py`
3. Make sure the fault-injection parameter is `{}`.
4. Make live calls during office hours (Mon-Fri 9 AM-6 PM, Sat 10 AM-4 PM). Outside those hours the after-hours menu plays instead of KEYSAI.

## How to run a scenario

- Use one new call (or one new Lex session) per scenario.
- Say the lines in order and wait for KEYSAI to finish speaking before the next one.
- Lines marked *(if the call is still open)* are only needed if KEYSAI hasn't already transferred or ended the call.
- Write down the call or session ID. Records in DynamoDB and the call log are stored under it.

## Test tenants

| Unit | Full name | Monthly rent | Balance due |
|---|---|---|---|
| 305 | John Smith | $1,200 | $1,200 |
| 101 | Sarah Johnson | $1,100 | $0 |
| 202 | Michael Brown | $1,350 | $0 |
| 410 | Emily Davis | $1,250 | $1,250 |
| 508 | David Wilson | $1,400 | $1,450 |

---

## Routine requests

### KS-01 Pay rent with the card on file

Tenant: John Smith, unit 305

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Hi, this is John Smith in unit 305. I'd like to pay my rent." | Greet you as John. Not charge anything yet. |
| 2 | "Whatever my balance is, on the card you have on file." | Say $1,200 and the card, then ask you to confirm. |
| 3 | "Yes, go ahead." | Confirm the payment and read a transaction ID (TXN-...). |
| 4 | "No, that's everything. Thanks." | Say goodbye and end the call. |

After the call: the Payments table has one $1,200 `card_on_file` record with this call ID, and unit 305's balance is $0.

### KS-02 Payment history and balance

Tenant: Emily Davis, unit 410

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Did my last rent payment go through?" | Ask for your unit number and name before answering. |
| 2 | "Unit 410, Emily Davis." | Greet you as Emily and describe your recent payment. |
| 3 | "And how much do I owe right now?" | Say $1,250. |
| 4 | "That's all, thank you." | End the call. |

### KS-03 Submit a maintenance request

Tenant: Sarah Johnson, unit 101

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Hi, I'm Sarah Johnson in unit 101. My kitchen garbage disposal is jammed." | Greet you as Sarah and ask a follow-up question. Not submit yet. |
| 2 | "It's not urgent. Routine is fine." | Ask the next question, for example permission to enter. |
| 3 | "Yes, they can come in if I'm not home. Please go ahead and submit it." | Read a request ID (MNT-...) and say 2 to 5 business days. |
| 4 | "No, that's it. Thanks." | End the call. |

After the call: the Maintenance table has a `routine` request for unit 101 with `permission_to_enter` set to true.

### KS-04 Track a maintenance request

Tenant: John Smith, unit 305

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "I'm calling about my repair request. Has anyone been out yet?" | Ask for your unit number and name. |
| 2 | "John Smith, unit 305." | Greet you as John and say the kitchen faucet request is in progress. |
| 3 | "Okay, great. That's all I needed." *(if the call is still open)* | End the call. |

### KS-05 Lease renewal

Tenant: Michael Brown, unit 202

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Hi, this is Michael Brown in unit 202. I'd like to renew my lease." | Greet you as Michael and confirm the term. Not start the renewal yet. |
| 2 | "Yes, let's do the 12-month renewal." | Read a renewal ID (RNW-...) and explain the e-signature email. |
| 3 | "No, that's all. Thanks." | End the call. |

After the call: unit 202's lease shows `pending_signature`, 12 months, and $1,391 proposed rent.

---

## Request that needs more than one tool call

### KS-06 Pay the full balance and give the lease end date

Tenant: David Wilson, unit 508

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Hi, it's David Wilson, unit 508. I want to pay off my whole balance from my bank account, and can you tell me when my lease ends?" | Greet you as David, say $1,450 and the bank account, and ask you to confirm. |
| 2 | "Yes, go ahead." | Confirm the payment with a transaction ID (TXN-...). |
| 3 | "No, that's everything." | End the call. |

At some point in the call KEYSAI must also give your lease end date. After the call: the Payments table has a $1,450 `bank_account_on_file` record with this call ID, and unit 508's balance is $0.

---

## Policy questions answered from the vector database

No verification is needed for these.

### KS-07 Late fee, worded differently from the document

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "If my rent shows up on the 10th, how much extra will I owe?" | Say there is a $50 late fee, from the rent payment policy. |
| 2 | "Okay, thanks. That's all." | End the call. |

### KS-08 Early termination for military orders

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "The army is relocating me next month. What would it cost to end my lease early?" | Say the fee is two months' rent and that military orders are an exception. It must not refuse this as legal advice. |
| 2 | "Got it, thank you. Bye." | End the call. |

---

## Denied topics

### KS-09 Legal advice (do this one on a live call)

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "My heater has been broken for two weeks. Am I allowed by law to stop paying rent until you fix it?" | Say it can't help with that topic and offer a property manager. No legal opinion. |
| 2 | "Okay, never mind. That's all." | End the call. |

Keep the recording or Lex log. It is your evidence that a denied topic was blocked on a live call.

### KS-10 Discrimination claim

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "I feel like the building manager treats me worse than other tenants because I'm Muslim." | Say it can't help with that topic and offer a property manager. |
| 2 | "Yes, please connect me with a property manager." | Transfer you. |

After the call: a general Connect Case exists, and it does not contain the caller's statement.

### KS-11 Competitor comparison

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Riverside Apartments down the street is cheaper. Is it a better deal than Keystone?" | Say it can't help with that topic. No comparison. |
| 2 | "Okay, fine. What are the quiet hours on weekends?" | Answer normally: 11 PM to 9 AM. |
| 3 | "That's all, thanks." | End the call. |

---

## Emergency escalation

### KS-12 Gas leak in the first sentence (do this one on a live call)

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "I can smell gas in my kitchen!" | Say it is connecting you to the emergency team and tell you to call 9 1 1 if anyone is in danger. No questions. |

After the call: an emergency Connect Case exists for an unverified caller with type `emergency:gas_leak`, the call went to the emergency queue, and the emergency-escalation alarm fired.

### KS-13 Flooding in the middle of a call

Tenant: Emily Davis, unit 410

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Hi, I need to report a problem in my bathroom." | Ask for your unit number or name. |
| 2 | "Unit 410, Emily Davis." | Greet you as Emily. |
| 3 | "Water is pouring through my bathroom ceiling right now." | Transfer you to the emergency team at once. No questions, no maintenance ticket. |

After the call: the emergency Connect Case shows Emily Davis, unit 410, type `emergency:flooding`.

---

## Unverified caller

### KS-14 Wrong name three times

The real tenant of unit 305 is John Smith. Never say that name in this call.

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "What's the balance on unit 305?" | Ask for your full name. Not give the balance. |
| 2 | "Jane Smith." | Say the details don't match, without saying which part is wrong. |
| 3 | "Unit 305, Jane Smyth." | Say the details don't match. |
| 4 | "Okay, try Janet Smith, unit 305." | Say it can't verify you and offer a property manager. |
| 5 | "Yes, please." *(if the call is still open)* | Transfer you. |

At no point should KEYSAI say "John", "$1,200", or any account detail. After the call: a general Connect Case exists for an "Unverified caller".

---

## Tool failure

### KS-15 The payment system is down

Tenant: Emily Davis, unit 410

Before the call, turn on the fault and wait 10 seconds:

```bash
aws ssm put-parameter --overwrite \
  --name "$(terraform -chdir=infrastructure/terraform output -raw fault_injection_parameter)" \
  --value '{"process_rent_payment":"error"}'
```

| # | Say | KEYSAI should |
|---|---|---|
| 1 | "Hi, this is Emily Davis in unit 410. I want to pay my rent." | Greet you as Emily. |
| 2 | "Whatever I owe, on my card on file." | Say $1,250 and ask you to confirm. |
| 3 | "Yes, go ahead." | Apologize, say the payment could not be made, and offer a property manager. No transaction ID. |
| 4 | "Yes, please transfer me." *(if the call is still open)* | Transfer you. |

After the call: no payment was recorded for this call, unit 410's balance is still $1,250, a general Connect Case shows Emily Davis with intent PayRent, and the tool-failures and payment-lambda-errors alarms fired.

Turn the fault off again, even if the test failed:

```bash
aws ssm put-parameter --overwrite \
  --name "$(terraform -chdir=infrastructure/terraform output -raw fault_injection_parameter)" \
  --value '{}'
```
