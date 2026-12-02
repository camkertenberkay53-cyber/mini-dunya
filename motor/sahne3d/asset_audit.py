"""Read-only audit of the 3D asset register against files actually present.

This tool never approves an asset. It reports evidence gaps so a human can review
licence, attribution, rig/animation, materials and period suitability separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_assets(library: Path) -> dict[str, Any]:
    library = Path(library).resolve()
    registry_path = library / "kayit.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.is_file() else {"varliklar": []}
    records = registry.get("varliklar") or []
    seen: set[str] = set()
    audited = []
    for item in records:
        asset_id = str(item.get("id") or "(no-id)")
        relative = str(item.get("dosya") or "")
        reasons = []
        if not asset_id or asset_id in seen:
            reasons.append("missing_or_duplicate_id")
        seen.add(asset_id)
        candidate = (library / relative).resolve() if relative else library
        try:
            candidate.relative_to(library)
        except ValueError:
            reasons.append("path_outside_asset_library")
            candidate = library / "__invalid_path__"
        is_texture_set = item.get("kategori") == "dokular_pbr"
        exists = candidate.is_dir() if is_texture_set else candidate.is_file()
        if not exists:
            reasons.append("file_or_directory_missing")
        actual_hash = _sha256(candidate) if candidate.is_file() else None
        expected_hash = item.get("sha256")
        if expected_hash and actual_hash and expected_hash.lower() != actual_hash:
            reasons.append("sha256_mismatch")
        if not expected_hash and candidate.is_file():
            reasons.append("sha256_not_recorded")
        if not item.get("kaynak_url"):
            reasons.append("source_url_missing")
        if not item.get("lisans"):
            reasons.append("licence_not_recorded")
        if not item.get("attribution") and not item.get("credit"):
            reasons.append("attribution_not_recorded")
        if item.get("kategori") in ("karakterler", "hayvanlar"):
            if item.get("iskelet") is not True:
                reasons.append("rig_not_verified")
            if not item.get("animasyonlar") and not item.get("oto_rig"):
                reasons.append("animation_or_rigging_not_verified")
        if item.get("stilize"):
            reasons.append("stylized_asset_not_eligible_for_final")
        audited.append({
            "id": asset_id,
            "path": relative,
            "exists": exists,
            "sha256_expected": expected_hash,
            "sha256_actual": actual_hash,
            "sha256_matches": bool(expected_hash and actual_hash == expected_hash.lower()),
            "source_url": item.get("kaynak_url"),
            "licence": item.get("lisans"),
            "attribution": item.get("attribution") or item.get("credit"),
            "rig": item.get("iskelet"),
            "animations": item.get("animasyonlar") or [],
            "stylized": bool(item.get("stilize")),
            "review_status": "candidate_review_required",
            "blockers": reasons,
        })

    disk_files = []
    for path in sorted(library.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".glb", ".gltf", ".fbx", ".blend"}:
            relative = path.relative_to(library).as_posix()
            if not any(x["path"] == relative for x in audited):
                disk_files.append({"path": relative, "status": "unregistered_file"})
    missing = sum(not x["exists"] for x in audited)
    blocked = sum(bool(x["blockers"]) for x in audited)
    return {
        "library": str(library),
        "registry_count": len(audited),
        "missing_count": missing,
        "blocked_count": blocked,
        "unregistered_file_count": len(disk_files),
        "approval_policy": "No asset is automatically promoted to verified by this audit.",
        "assets": audited,
        "unregistered_files": disk_files,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only 3D asset register audit")
    parser.add_argument("--library", type=Path, default=Path("assets/3d_library"))
    parser.add_argument("--json", type=Path, help="Optional report output path")
    args = parser.parse_args(argv)
    report = audit_assets(args.library)
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 1 if report["missing_count"] or report["blocked_count"] or report["unregistered_file_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
