"""
embedder.py — 调用 OpenAI 兼容 embedding API 向量化文本，只用标准库。
"""

import json
import urllib.error
import urllib.request
from typing import List


def embed_text(text: str, api_url: str, api_key: str, model: str) -> List[float]:
    """单条文本向量化，返回 float 列表。"""
    return embed_batch([text], api_url, api_key, model)[0]


def embed_batch(
    texts: List[str],
    api_url: str,
    api_key: str,
    model: str,
    batch_size: int = 20,
) -> List[List[float]]:
    """
    批量向量化，每批最多 batch_size 条。
    返回与 texts 等长的向量列表。
    """
    results: List[List[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        payload = {"model": model, "input": batch}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            api_url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError) as e:
            raise ConnectionError(f"Embedding API 调用失败：{e}") from e

        # OpenAI embedding 响应：result["data"] 按 index 排序
        items = sorted(result["data"], key=lambda x: x["index"])
        for item in items:
            results.append(item["embedding"])

    return results
