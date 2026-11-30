"""Form structural fingerprinting and snapshot version diffing (Stage 32)."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from urllib.parse import urlparse


class FormVersioningEngine:
    """Computes stable structural fingerprints and diffs across inspection snapshots."""

    def compute_form_fingerprint(
        self,
        provider_id: str,
        page_url: str,
        step_key: str,
        classified_fields: list[dict[str, Any]],
    ) -> str:
        """Computes a resilient fingerprint ignoring transient styling/timestamps."""
        parsed = urlparse(page_url)
        canonical_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"

        signature_fields = []
        for f in sorted(classified_fields, key=lambda x: (x.get("order_index", 0), x.get("field_key", ""))):
            signature_fields.append({
                "key": f.get("field_key"),
                "control_type": str(f.get("control_type")),
                "semantic_category": str(f.get("semantic_category")),
                "label": (f.get("question_text") or "").lower().strip(),
                "requiredness": str(f.get("requiredness")),
                "option_count": len(f.get("options", [])),
            })

        payload = json.dumps(
            {
                "provider_id": provider_id,
                "url": canonical_url,
                "step": step_key,
                "fields": signature_fields,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]

    def diff_snapshots(
        self,
        old_fields: list[dict[str, Any]],
        new_fields: list[dict[str, Any]],
    ) -> dict[str, Any]:
        old_map = {f["field_key"]: f for f in old_fields}
        new_map = {f["field_key"]: f for f in new_fields}

        added = [k for k in new_map if k not in old_map]
        removed = [k for k in old_map if k not in new_map]
        modified: list[str] = []

        for k in set(old_map) & set(new_map):
            o, n = old_map[k], new_map[k]
            if (
                o.get("requiredness") != n.get("requiredness")
                or o.get("question_text") != n.get("question_text")
                or len(o.get("options", [])) != len(n.get("options", []))
            ):
                modified.append(k)

        return {
            "has_changes": bool(added or removed or modified),
            "added_fields": added,
            "removed_fields": removed,
            "modified_fields": modified,
        }


form_versioning_engine = FormVersioningEngine()
