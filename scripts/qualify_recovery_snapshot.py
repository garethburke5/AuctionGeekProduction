"""Qualify known description-only degradations without bypassing integrity checks."""
import json
from pathlib import Path

KNOWN_DETAIL_GAPS = {"Auction House South Yorkshire", "Sutton Kersh", "Auction House North West"}

def qualify(path=Path("data/properties.json")):
    d = json.loads(path.read_text(encoding="utf-8"))
    integrity = d["integrity"]
    quality = integrity["source_quality"]
    qualified = []
    for h in d["source_health"]:
        name = h["source"]
        q = quality.get(name) or {}
        if name not in KNOWN_DETAIL_GAPS or h.get("status") not in {"LIVE", "DEGRADED"}:
            continue
        if not h.get("authoritative_snapshot") or not q.get("lots"):
            continue
        rich, images = q.get("rich_coverage_pct", 0), q.get("image_coverage_pct", 0)
        if rich >= 60 or images < 80:
            continue
        expected = h.get("expected_count")
        if not expected or h.get("lots_seen") != expected:
            continue
        reason = f"Catalogue count reconciled ({expected}); only {rich}% of active listings have rich particulars. Consult the auctioneer for missing detail."
        h["status"] = "DEGRADED"
        h["authoritative_snapshot"] = False
        h["coverage_status"] = "DEGRADED"
        h["coverage_failure_reason"] = reason
        h["message"] = (str(h.get("message") or "") + " " + reason).strip()
        h["particulars_quality_degraded"] = True
        qualified.append(name)
    integrity["particulars_quality_degraded_sources"] = sorted(set(integrity.get("particulars_quality_degraded_sources", [])) | set(qualified))
    from source_manifest import manifest_coverage
    integrity["target_coverage"] = manifest_coverage(d["source_health"])
    integrity["acceptance_ready"] = integrity["target_coverage"]["acceptance_ready"]
    from source_reconciliation import attach
    attach(d)
    path.write_text(json.dumps(d, indent=2), encoding="utf-8")
    print("PARTICULARS QUALITY DEGRADATIONS:", qualified)

if __name__ == "__main__":
    qualify()
