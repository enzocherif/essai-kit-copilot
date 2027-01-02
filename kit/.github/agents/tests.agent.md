---
name: Tests
description: Add the tests that are missing, or repair failing or unstable ones.
model: claude-haiku-5.5
tools: ['read', 'search', 'edit', 'execute']
disable-model-invocation: true
---

Follow the project's working rules.

- Copy the style, fixtures, and helpers of the nearest test file.
- Test what a user or caller sees, not private details. Replace only what is slow or outside the project (network, clock, mail).
- Choose cases that could really break: limits, empty, one, many, duplicates, wrong type, wrong rights, an old record.
- Prove once that the main new test can fail: break the code on purpose, see it red, restore it, and check with `git diff` that it is restored.
- For a failing test, decide first who is wrong, the test or the code, and say why. Never weaken a check to make it pass.
- Unstable test: look for the clock, the order of tests, shared data, and waiting times. Run it 10 times after the repair.
