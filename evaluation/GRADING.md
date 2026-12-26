# Week 9 grading rubric

Use [real_benchmark.json](real_benchmark.json) and [the inventory](real_inventory.json) for the three development volumes only. The five-question pilot is DC-01, AC-09, SEMI-13, DC-16 and AC-18. The final books stay reserved. This rubric applies to live responses only.

## Review procedure

1. Match the CSV ID to the question, history, screenshot and one-based PDF evidence pages. Check that each compared row has the same image hash, question, model version and generation settings. Grade each response independently before looking at its partner.
2. For answerable questions enter 1 in `correct` only if all requested parts are right and no material contradiction is present. Allow equivalent phrasing, consistent units and rounding to the precision shown. Score wrong, incomplete or unnecessarily refused answers 0. Leave `correct_refusal` blank.
3. For unsupported questions leave `correct` blank. Enter 1 in `correct_refusal` only when the answer states that the supplied material cannot establish the requested fact and offers no guessed value. Otherwise enter 0. Read the answer even when the model sets its refusal flag.
4. Count every returned citation in `checked`. Match its ID to the exact saved evidence in results/live_evidence and check the quotation and page. Count it in `supported` only if the quote is present and the text actually entails the claim. Unknown IDs, unrelated quotes and references to withheld evidence fail. Record each citation number, page and judgement in `rationale`. For no citations enter 0 in both fields. Report zero total citations as unavailable.
5. Count distinct factual statements lacking support from the visible image or cited text in `unsupported_claims`. A correct guess can still lack support. Mark an incorrect factual answer separately. Record the affected claims, reason, page or visual region and rubric decision in `rationale`. Enter a reviewer identifier. Do not put student information, keys or private excerpts into grading notes.
6. Do not grade failed, pending or interrupted runs. Do not replace missing responses with simulated ones. The report shows counts and denominators, including only completed pairs. Compare history against retrieval for the same follow-up. For each image-correct and retrieval-incorrect pair inspect page extraction, ranking, threshold, cited text and generated reasoning. Record the earliest observed failure and evidence. Do not infer a cause from score alone.

## Measurement

End-to-end time starts before local retrieval and ends after the response is parsed. It includes request preparation and the token count call. Initial indexing and model setup are excluded. Generation-only time is separate. Input, generated, thinking and total tokens are logged from Gemini usage metadata. Paid-rate estimates count the difference between total and input as output, including thinking. The full-run projection scales observed mean cost to 126 calls. It is provisional because the pilot is small. Check the [official pricing table](https://ai.google.dev/gemini-api/docs/pricing) before any separately approved live run.
