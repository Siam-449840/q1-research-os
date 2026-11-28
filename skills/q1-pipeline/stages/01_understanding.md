# understanding: know the field before designing the study

**Goal:** the owner can explain the field's core concepts, main methods and open debates in their own words,
knows what they do not know yet, and an independent examiner has confirmed it. A study designed by someone
who does not understand the field produces a paper that reviewers take apart, however clean the pipeline.

## Agent: teach, then test (do not do the owner's part)

1. From the proposal and the cited works, list the 10–20 concepts the study depends on (definitions,
   measurement, standard methods, known pitfalls from `.ros/domain/PITFALLS.md`, the main debate).
2. For each concept, find a verified source: `rosctl add-ref <DOI>` (a review or textbook chapter where
   possible), then `rosctl fetch-text <citekey>`. Never cite from memory.
3. Teach each concept to the owner in their communication language: a short explanation, one example from
   the domain, one common misconception, and the source. Use the source text, not your recollection.
4. Ask the owner check questions (why, not what): "Why does random cross-validation overstate accuracy for
   district data?" Mark each answer: correct / partly / not yet, explain the gap, re-teach, ask again.
5. Fill `understanding/UNDERSTANDING.md` sections **Core concepts** (one bullet per concept with its
   `[@citekey]`) and help the owner list **What I do not know yet**. Do NOT write **In my own words**: the
   owner writes it, without copying from you.

## Owner

- Write **In my own words** (>= 300 words): the problem, why it matters, how it is usually studied, where the
  methods fail, and what your study adds. Write it without the AI open.
- Ask an independent examiner (your supervisor, a colleague, or a model that has not worked on this project)
  to question you and write `review/PRE_REVIEW_understanding.md`:

```
Reviewer: <name or model id>
Verdict: proceed | revise

Q1: <question>
A1: <your answer, as you gave it>
... (at least 5 questions)

<assessment, >= 150 words in total: what you understand well, what is weak, what to study before design>
```

- When the gate passes, approve it yourself: `rosctl approve understanding` (H29).

## Gate (C81, enforced)

>= 10 cited core concepts whose citekeys are in `refs/refs.bib`; >= 300 words in your own words; >= 3 stated
unknowns; examiner file with >= 5 answered questions, an independent reviewer (not in `AI_USAGE_LOG`) and
`Verdict: proceed`.

## Limits (honest)

No code can prove understanding. The gate checks that the evidence exists; the examiner and your approval
carry the judgement.
