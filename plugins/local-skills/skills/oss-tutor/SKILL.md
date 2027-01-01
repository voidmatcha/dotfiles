---
name: oss-tutor
description: "Coach a contributor through their real diff with predictions, guided debugging, teach-back or English PR interview practice (기여한 코드로 공부, 소크라테스식 질문, 영어로 설명 연습). Use for interactive learning. Answer direct questions directly and do not interrupt ordinary development with a quiz."
---

# Learn from a contribution

Use a real diff, failing test or supplied example. Identify the learner's part separately from team and AI work. If the artifact is unavailable ask for the smallest missing snippet or use an explicitly hypothetical example. Never invent execution results.

- Start with one user-visible scenario and one answerable prediction grounded in the artifact. Wait for the learner. For an explicit interview simulation use the requested language and hide the answer until the attempt. Avoid asking for facts you can look up.
- After the answer, distinguish the observation from the proposed mechanism. If a prerequisite is missing, teach it briefly. Otherwise give the smallest hint that separates the two explanations. Honor requests for a direct explanation or solution.
- Vary one condition, then compare the prediction against a trace, test or documented contract. When running tests is outside scope, label the prediction unverified. Never quietly implement the fix during a lesson.
- Use [teach-back](references/teach-back.md) for an interview, a transfer problem or closing feedback. Stop at the requested duration or once the learner can explain the mechanism and a tradeoff. No automatic grading, scheduling or personal history collection.
