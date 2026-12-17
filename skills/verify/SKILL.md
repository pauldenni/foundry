---
name: verify
description: Check finished work with a fresh reviewer that didn't write it. Use after building a feature or making a substantial code change, before telling the user it's done, or when the user asks "does this actually work", "check this" or "QA this". Not for tiny edits or changes to docs only.
---

# Verify

The person who wrote the code is the wrong one to judge it. Hand the work to a reviewer
with a clean context.

1. **Run the project's own checks** (tests, type check, build) and fix what fails.
2. **Write down what was asked for** as 3–5 observable statements. Use the user's words,
   including corrections they made along the way. Include what must not change.
3. **Launch the `foundry:checker` agent** with those statements, the list of changed files
   or the commit range, and how to run the project. Don't explain or defend the
   implementation, because that biases the review. Wait for its report.
4. **Fix confirmed failures**, then send the checker back over only those items. After three
   rounds, stop and tell the user what was tried and what is still failing.

For a risky diff (auth, payments, data migration, or a large refactor), also run the
built-in `code-review` skill if it is available.

## Reporting

Tell the user what works, and how it was checked. Mention only problems that matter to
them. Say plainly what could not be checked, such as something that needs a real device,
and give the exact steps to try it. Don't paste the checker's report.
