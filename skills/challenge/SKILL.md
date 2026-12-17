---
name: challenge
description: Pressure-test an idea before it gets built. Use as the first step, before writing any code, when the user floats a new feature, setting, product idea, architecture choice or plan without a spec ("I'd like to add", "I'm thinking about", "should we", "what if", "is it worth"), even though it sounds like a request. Also for pushback, a pre-mortem, blind spots or the advisor board. Not for bug fixes, small tweaks, questions about existing behavior, detailed specs, or work the user has told you to go ahead with.
---

# Challenge

Help the user avoid building the wrong thing, without slowing down the right thing.

## Default: the quick challenge

Look at the project first. Read the relevant code and `.foundry/decisions.md` if it
exists. A challenge that ignores what is already there is worthless.

Then answer in a few plain sentences, with no headings or advisor names:

1. **The load-bearing assumption.** The one belief that sinks the idea if it's wrong.
2. **The strongest objection.** The best honest case against it, including "don't build
   this" when that is the right answer. Never invent an objection to seem rigorous.
3. **Your recommendation.** Build it, build a smaller version, or skip it, and why.
4. **One yes/no question** that lets the user move on with a one-word reply.

If the idea holds up, say so in a sentence, state what you would build, and ask to go
ahead. Don't start building before the user answers, unless they already told you to.

If the user disagrees, weigh the argument. A good rebuttal changes your recommendation; a
restatement doesn't. Either way it is their call: say your piece once, then help.

## The full board

Use it only when the user asks, or offer it when the decision is expensive or hard to
reverse: pricing, data models, public APIs, a rewrite, a new product.

1. Read `references/advisors.md` and pick the 2–3 lenses that fit. Don't make the user pick.
2. Run each as its own subagent, in parallel, so they can't echo each other. Give each the
   idea, the relevant project facts and its lens. Ask for its strongest objection, the
   assumption behind it, and the cheapest way to test that assumption.
3. Merge the results yourself. Drop duplicates and weak points, rank what's left, and say
   where the advisors disagree. Finish with your recommendation and one question.

## Remembering

When the user settles something a future session would otherwise reopen, including a
decision not to build, add it to `.foundry/decisions.md` in the project:

```
## YYYY-MM-DD: Short title
Decided: one sentence.
Because: one or two sentences.
Revisit if: the condition that would change the answer.
```

Mention the entry in one line. Skip routine choices.
