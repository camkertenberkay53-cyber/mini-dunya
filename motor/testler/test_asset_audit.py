"""Regression tests for the read-only 3D asset evidence audit."""
import hashlib
import json

from motor.sahne3d.asset_audit import audit_assets


def test_asset_audit_checks_file_hash_and_does_not_auto_approve(tmp_path):
    library = tmp_path / "library"
    (library / "karakterler").mkdir(parents=True)
    model = library / "karakterler" / "warrior.glb"
    model.write_bytes(b"fake-glb-content")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    (library / "kayit.json").write_text(json.dumps({"varliklar": [{
        "id": "karakterler-warrior",
        "kategori": "karakterler",
        "dosya": "karakterler/warrior.glb",
        "sha256": digest,
        "kaynak_url": "https://example.invalid/model.glb",
        "lisans": "CC0",
        "attribution": "Creator",
        "iskelet": True,
        "animasyonlar": ["Idle", "Run"],
    }]}), encoding="utf-8")

    report = audit_assets(library)

    assert report["registry_count"] == 1
    asset = report["assets"][0]
    assert asset["sha256_matches"] is True
    assert asset["review_status"] == "candidate_review_required"
    assert report["approval_policy"].startswith("No asset is automatically promoted")


def test_asset_audit_reports_missing_file_and_missing_licence_evidence(tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    (library / "kayit.json").write_text(json.dumps({"varliklar": [{
        "id": "missing",
        "kategori": "karakterler",
        "dosya": "karakterler/missing.glb",
    }]}), encoding="utf-8")

    asset = audit_assets(library)["assets"][0]
    assert asset["exists"] is False
    assert "file_or_directory_missing" in asset["blockers"]
    assert "licence_not_recorded" in asset["blockers"]
    assert "source_url_missing" in asset["blockers"]


def test_asset_audit_rejects_paths_outside_library(tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    outside = tmp_path / "secret.glb"
    outside.write_bytes(b"not an asset")
    (library / "kayit.json").write_text(json.dumps({"varliklar": [{
        "id": "escape",
        "kategori": "silah_kusatma",
        "dosya": "../secret.glb",
    }]}), encoding="utf-8")

    asset = audit_assets(library)["assets"][0]
    assert asset["exists"] is False
    assert "path_outside_asset_library" in asset["blockers"]


def test_asset_audit_finds_unregistered_models(tmp_path):
    library = tmp_path / "library"
    (library / "doga").mkdir(parents=True)
    (library / "doga" / "tree.glb").write_bytes(b"tree")
    (library / "kayit.json").write_text('{"varliklar": []}', encoding="utf-8")

    report = audit_assets(library)
    assert report["unregistered_file_count"] == 1
    assert report["unregistered_files"][0]["path"] == "doga/tree.glb"
