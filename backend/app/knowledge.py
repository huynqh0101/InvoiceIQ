"""Read-only policy retrieval (PostgreSQL hybrid FTS + vector) and supplier memory.

Uses deterministic local embeddings so retrieval works offline without external
model keys, and uses PostgreSQL GIN tsvector + vector similarity (upgrading to
pgvector automatically when the extension is available on the server).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

TOKEN = re.compile(r"[a-zA-Z0-9À-ỹ]+")

DEFAULT_POLICIES: list[dict[str, str]] = [
    {
        "id": "POL-01",
        "title": "Xác nhận số lượng nhập kho",
        "text": "Chỉ phiếu nhập kho xác nhận hàng đã nhập. Thư hẹn giao hàng chỉ phản ánh kế hoạch.",
    },
    {
        "id": "POL-02",
        "title": "Xử lý chênh lệch đơn giá",
        "text": "Khi có chênh lệch đơn giá so với đơn mua hàng, cần xác minh lại hợp đồng với bộ phận mua hàng.",
    },
    {
        "id": "POL-03",
        "title": "Kiểm soát vượt đơn đặt hàng",
        "text": "Hóa đơn hoặc lượng nhập vượt số lượng đặt mua trên PO phải chuyển kiểm tra thủ công.",
    },
]


def embed(text: str, dim: int = 64) -> list[float]:
    """Build a deterministic L2-normalized bag-of-tokens embedding."""
    vector = [0.0] * dim
    for token in TOKEN.findall(text.lower()):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        slot = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[slot] += sign
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(left, right))


def retrieve_policies(
    query: str, policies: list[dict], *, top_k: int = 3
) -> list[dict]:
    """Rank policy passages inside the current run's immutable snapshot."""
    if not policies:
        return []
    query_vec = embed(query)
    query_tokens = set(TOKEN.findall(query.lower()))

    def score(item: dict) -> tuple[float, int, str]:
        text = str(item.get("text", ""))
        item_tokens = set(TOKEN.findall(text.lower()))
        overlap = len(query_tokens & item_tokens)
        similarity = cosine_similarity(query_vec, embed(text))
        return (similarity + 0.1 * overlap, overlap, str(item.get("id", "")))

    ranked = sorted(policies, key=score, reverse=True)
    return ranked[:top_k]


def upsert_policies(db, policies: Sequence[dict[str, str]] = DEFAULT_POLICIES) -> int:
    """Idempotently store synthetic policy documents and their embeddings in PostgreSQL."""
    count = 0
    for item in policies:
        title = item.get("title", item["id"])
        text = item["text"]
        vec = embed(f"{title} {text}")
        db.execute(
            """INSERT INTO policy_documents(id, title, content, embedding)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (id) DO UPDATE
               SET title = EXCLUDED.title,
                   content = EXCLUDED.content,
                   embedding = EXCLUDED.embedding,
                   updated_at = now()""",
            (item["id"], title, text, vec),
        )
        count += 1
    return count


def hybrid_search_policies(db, query: str, *, top_k: int = 3) -> list[dict]:
    """Hybrid search over policy_documents combining GIN tsvector FTS and vector cosine."""
    query_vec = embed(query)
    rows = db.execute(
        """SELECT id, title, content, embedding,
                  ts_rank_cd(search_tsv, plainto_tsquery('simple', %s)) AS fts_rank
           FROM policy_documents""",
        (query,),
    ).fetchall()
    if not rows:
        return []

    scored = []
    for row in rows:
        sim = cosine_similarity(query_vec, row["embedding"])
        fts = float(row["fts_rank"] or 0.0)
        combined = 0.65 * sim + 0.35 * fts
        scored.append(
            (
                combined,
                row["id"],
                {"id": row["id"], "title": row["title"], "text": row["content"]},
            )
        )
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:top_k]]


def supplier_memory(
    db, supplier: str, exclude_case_id=None, *, limit: int = 5
) -> list[dict]:
    """Fetch read-only historical case decisions for the same supplier."""
    rows = db.execute(
        """SELECT c.id, c.fields->>'number' AS invoice, c.fields->>'po' AS po,
                  c.state, d.action, d.reason
           FROM cases c
           JOIN decisions d ON d.case_id = c.id
           WHERE c.fields->>'supplier' = %s
             AND (%s::uuid IS NULL OR c.id <> %s::uuid)
           ORDER BY c.created_at DESC, d.submitted_version DESC
           LIMIT %s""",
        (supplier, exclude_case_id, exclude_case_id, limit),
    ).fetchall()
    return [
        {
            "case_id": str(row["id"]),
            "invoice": row["invoice"] or "",
            "po": row["po"] or "",
            "state": row["state"],
            "action": row["action"],
            "reason": row["reason"],
        }
        for row in rows
    ]
