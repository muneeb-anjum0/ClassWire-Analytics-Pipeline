# Assisted data repair

The sync worker uses a local Qwen3 VL 4B Instruct Q4_K_M model through llama.cpp. The model file stays outside the repository. Compose runs inference on CPU and GPU.

Each imported row is checked before inference. Complete valid rows bypass the model. A bad row is eligible only when its own allowlisted source cells contain a field-specific replacement. A missing course code can be recovered from a single explicit letter-and-number code in its original course cell. Conflicting candidates remain unresolved.

The model selects candidates. Python verifies the selection, rejects changes outside the candidate fields, and requires a reduction in validation errors. It cannot supply a room, teacher, time or code from general knowledge. No correction can establish that the university's source is factually correct.

Accepted changes retain original cells and the decision inside the immutable bulletin. The raw.ai_repairs table caches decisions by policy version, row and candidates. Unchanged source snapshots skip inference. Unavailable inference leaves the original row intact and is retried on later checks. dbt validates the resulting rows again before publication.

Quality checks cover missing fields, placeholders, invalid course codes, control characters, oversized fields, invalid delivery modes, time ranges and duplicate class identities. Unresolved rows remain quarantined and visible in quality review. The review table displays the model decision status when applicable.

Faculty names and room labels are retained from the source. Room grouping includes campus to prevent identical room numbers at different campuses from merging. The warehouse preserves earlier imported revisions.

The separate extraction CLI remains available for manual experiments. Its output requires review and does not bypass these publication checks.

Policy v2 also recognizes explicit location suffixes in merged faculty cells (Meeting Room, FM Radio, MCR, Outdoor Activity) and a teacher suffix following the credit tuple in the original course cell. The model must select these exact strings. Splitting an existing faculty cell requires an accepted room correction in the same patch. A policy change rechecks previously reviewed rows. The Data quality view lists excluded rows with their source fields, failed checks and model status, and offers a CSV export.

Policy v3 rejects incomplete splits of merged room and teacher values. Its selector and the deterministic baseline are compared in the [fixed synthetic evaluation](../evaluation/README.md). No accuracy advantage was observed on that small set.
