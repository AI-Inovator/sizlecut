# On-device speech

**Compact desktop copy.** On first use the app retrieves the 1.62 GB large-v3-turbo weight file from a pinned public Hugging Face revision over HTTPS. It checks size and SHA-256 before using the local cache. No owner setup or account is needed. A blocked or invalid transfer stops preparation. The full desktop archive includes the weights. The optional agent mirrors require the full archive.

The offline model is the multilingual large-v3-turbo CTranslate2 conversion at revision 4df90f75321148c3a29a9e2351b7ddf8f5b115a8. scripts/model.json pins every deployed model file. The arm64 CPU runtime selects its supported computation type. It uses automatic language detection, beam size five and word timestamps for episodes. It does not use MLX, a remote service, an ONNX VAD runtime or a smaller fallback.

Transcript receipts bind the model manifest, episode digest and saved output. Candidate indexes additionally depend on editor code. The editorial and music-direction vocabulary is optimized for English. Speech recognition is fallible and noisy recordings may be rejected. Exact review corrections override the transcript.
