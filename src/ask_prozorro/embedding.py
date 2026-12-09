import hashlib
import os
import shutil
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

DIMENSION = 384
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
SOURCE = f"https://huggingface.co/intfloat/multilingual-e5-small/resolve/{REVISION}"
FILES = {"model.onnx": f"{SOURCE}/onnx/model.onnx", "tokenizer.json": f"{SOURCE}/tokenizer.json"}


def download_model(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        target = folder / name
        if target.exists():
            continue
        with tempfile.NamedTemporaryFile(delete=False) as handle, urllib.request.urlopen(url, timeout=120) as response:
            shutil.copyfileobj(response, handle)
        shutil.copyfile(handle.name, target)
        os.unlink(handle.name)
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in FILES}


def fetch_model(client, volume):
    folder = Path(os.getenv("MODEL_DIR", Path(tempfile.gettempdir()) / f"e5_{REVISION[:8]}"))
    folder.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = folder / name
        if not target.exists():
            partial = target.with_suffix(".part")
            with partial.open("wb") as handle:
                shutil.copyfileobj(client.files.download(f"{volume}/{name}").contents, handle)
            partial.rename(target)
    return folder


class Embedder:
    def __init__(self, folder, threads=0, max_tokens=256):
        self.tokenizer = Tokenizer.from_file(str(Path(folder) / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_tokens)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = onnxruntime.InferenceSession(
            str(Path(folder) / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.inputs = {i.name for i in self.session.get_inputs()}

    def _batch(self, texts):
        encoded = self.tokenizer.encode_batch(texts)
        ids = np.array([e.ids for e in encoded], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        hidden = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
        weights = mask[:, :, None].astype(np.float32)
        pooled = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
        return (pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).astype(np.float32)

    def _encode(self, texts, batch_size=32):
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        result = np.empty((len(texts), DIMENSION), dtype=np.float32)
        for start in range(0, len(order), batch_size):
            chunk = order[start : start + batch_size]
            result[chunk] = self._batch([texts[i] for i in chunk])
        return result

    def passages(self, texts):
        return self._encode([f"passage: {t}" for t in texts])

    def queries(self, texts):
        return self._encode([f"query: {t}" for t in texts])
