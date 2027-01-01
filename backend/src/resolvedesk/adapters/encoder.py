"""Load the pinned English encoder for local CPU probes."""

from fastembed import TextEmbedding
from huggingface_hub import snapshot_download

MODEL_REVISION = "d13954661f83248295ba75c1ed411eef3b7b936e"


def load_cpu_encoder() -> TextEmbedding:
    """Open pinned MiniLM weights and tokenizer without any remote inference."""
    snapshot = snapshot_download(
        repo_id="Qdrant/all-MiniLM-L6-v2-onnx",
        revision=MODEL_REVISION,
        allow_patterns=["*.json", "model.onnx"],
        token=False,
        etag_timeout=15,
    )
    return TextEmbedding(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        specific_model_path=snapshot,
        local_files_only=True,
        providers=["CPUExecutionProvider"],
        threads=2,
    )
