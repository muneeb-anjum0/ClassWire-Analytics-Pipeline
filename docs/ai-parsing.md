# Assisted row extraction

The optional local model service uses the existing LFM2.5 1.2B Instruct BF16 GGUF file. It runs through the CUDA build of llama.cpp with 20 layers requested on the GPU, six CPU threads, one request slot, and a 6 GB host-memory limit. Docker exposes the GPU; remaining model work and request processing use the CPU. The default model path is local and can be overridden with `CLASSWIRE_MODEL_PATH`. No weights are included in the repository.

The extractor handles one unfamiliar text row at a time. Schema-constrained decoding requests the eight canonical fields; a separate validator checks required fields, delivery mode, strict time ranges, and literal evidence in the source. Missing values, paraphrases, and inferred IDs are rejected rather than silently accepted.

Successful extraction means `needs_review`, not verified accuracy. The command writes a review report and a batch candidate compatible with the existing ingestion command. It never automatically ingests or overwrites a timetable. The candidate retains source text, model identity, and a source hash in its raw payload for investigation. Rejected rows remain in the local review report.

This is a conservative extraction adapter, not a trained timetable model or an automatic fallback for existing dbt parsing. It does not handle images, whole documents, or normalized time expressions. Daily orchestration still generates synthetic data. Real timetable imports use the separate ClassWire import contract and are labelled by source in the dashboard. Model availability or JSON validity is not a parsing accuracy benchmark.

Model: [LiquidAI LFM2.5 1.2B Instruct GGUF](https://huggingface.co/LiquidAI/LFM2.5-1.2B-Instruct-GGUF). Runtime: [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server). Model licensing remains governed by its publisher's terms.
