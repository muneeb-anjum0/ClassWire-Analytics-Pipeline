# Repair evaluation

A fixed set of 40 fictional rows tests the production candidate extraction and acceptance gate. No real timetable data or training data is included. Labels specify the exact expected final row. The model was not trained on these records.

The development set exposed a partial split: the model filled a missing room but retained the location suffix in the teacher field. Policy v3 requires both parts of that split. The final held-out set changes course codes, names, faculty, rooms and credit tuples; it shares the same four repair templates. This is a small regression evaluation, not evidence of broad language understanding.

## Recorded results

Qwen3 VL 4B Instruct Q4_K_M through the pinned llama.cpp runtime, temperature 0, six CPU threads, 20 GPU layers, 4,096-token context. Raw results, per-row outputs, runtime settings, fixture hash and execution timestamp are in [results.json](results.json).

| Measure | Rules only | Local model + gate |
| --- | --- | --- |
| Total rows | 40 | 40 |
| Invalid input rows | 36 | 36 |
| Eligible for evidence-backed repair | 20 | 20 |
| Correct accepted repairs | 20 / 20 | 20 / 20 |
| Incorrect accepted repairs | 0 | 0 |
| Eligible rows left unresolved | 0 | 0 |
| All rows left invalid | 16 / 40 | 16 / 40 |
| Ineligible rows preserved correctly | 20 / 20 | 20 / 20 |
| Selection time | <0.001 s | 24.208 s |

The model made no incorrect suggestions on the final set, so its natural incorrect-suggestion rejection rate is **not measurable** here. A separate injection test forced 20 unsupported room suggestions through the same gate; all 20 were rejected. That measures the gate, not the model's hallucination rate.

The deterministic baseline selects every unique field-specific candidate and uses the same acceptance gate. It matched the model's repair accuracy with much lower overhead. **This evaluation does not demonstrate an AI advantage.** The model remains an audited optional selector; the deterministic gate supplies the safety boundary.

## Examples and limits

- `Terrain Survey (2,1) Clara Moss` with faculty `TBD` permits the literal teacher suffix to be recovered.
- A missing room with no room evidence stays unresolved. Guessing a room would violate the labels.
- An interval ending before it starts stays unresolved; the system cannot decide which time is wrong.
- Two different course codes in the source cell remain ambiguous and bypass inference.
- The development partial-split failure is covered by a regression test. No further failures were observed on the final templates.

The 16 unresolved rows comprise four missing-evidence cases, four contradictory intervals, four ambiguous codes and four instruction-like source strings with no room evidence. Four valid rows bypass selection entirely. The 20 eligible rows cover embedded codes, teacher suffixes, explicit rooms and merged room/teacher cells, with five variants each.

## Reproduce

With the optional local model server running, from a Python environment containing the project:

```bash
python -m classwire_analytics.evaluate --cases evaluation/heldout.json --output evaluation/results.json --endpoint http://localhost:8083
```

This uses an empty in-memory decision cache for each case and never writes to PostgreSQL. A missing model causes the command to fail after recording unavailable cases, so an outage cannot be reported as a completed benchmark. The fixture builder reproduces the final held-out JSON. Do not use this set for prompt tuning and then claim independent evaluation.
