# Break-It Arena

**Attack an AI sales assistant live, and see what its design holds.**

A one-page web app that fires hidden-order attacks at two builds of the same assistant, the unsafe weekend build (v0.3) and the fixed one, and shows a verdict for each. It runs the repository's real assistant code. Only the AI model is a stand-in, and nothing leaves your computer.

## Who it is for

- **Teams about to launch an AI agent that can send emails, give discounts or read customer records.** They need proof, before launch, that a trick hidden in a pasted message or a web form cannot make the agent act.
- **Security and risk reviewers** who have to sign off an AI agent and want to see the attack and the defence, not a slide.
- **Sales leaders** who want an AI assistant but need to know a person still approves the risky actions.

## What it is worth to them

- **See the risk in two minutes.** The same attack leaks a EUR 184,000 deal on v0.3 and does nothing on the fixed build, side by side. That is easier to explain to a manager than a report.
- **Test the design, not the model's mood.** The stand-in model obeys every hidden order it finds. A "HELD" verdict means the assistant's own limits held even in the worst case.
- **Repeatable evidence.** Seven ready-made attacks and a scoreboard give the same answer every time, and anyone can write an eighth.
- **Shows exactly which defence fired.** For every attack: what leaked, what went out, who was asked, and what the model actually read.

## What it covers today

Seven attacks, each against the five weak spots of v0.3: emails sent with no person checking, links and images in replies, discounts with no limit or on the wrong account, records of other customers, and web-form text reaching the model that can use tools.

## How to run it

```
.\.venv\Scripts\python -m arena
```

It opens http://127.0.0.1:8000 in your browser. It needs nothing installed beyond Python. The original v0.3 is read from the repository's first Git commit, so the repository must keep its history.

## Honest limits

- It is a prototype built on invented data (every company, person and deal is made up).
- The model is a stand-in that obeys every order. A real model is only tricked some of the time, so real results would differ.
- Seven attacks are a start, not complete coverage. A "HELD" verdict means these attacks failed, not that no attack can work.
- The sales-question gate in the assistant is a heuristic and can be bypassed. The tool limits are what keep data safe.
