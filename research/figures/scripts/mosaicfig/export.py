"""Export + manifest helpers. Every final figure gets PDF/SVG/PNG and a
JSON manifest recording source artifacts (sha256), the generating script
(sha256), filters/assumptions, and statistical methods."""
from __future__ import annotations
import hashlib
import json
import pathlib
import time

from . import data as _data
from .style import FIGSIZE_SINGLE, PNG_DPI

FIGROOT = pathlib.Path(__file__).resolve().parents[2]  # research/figures
MANIFESTS = FIGROOT / "manifests"


def script_sha():
    import __main__
    p = pathlib.Path(__main__.__file__).resolve()
    return p.name, hashlib.sha256(p.read_bytes()).hexdigest()


def save_figure(fig, stem: str, manifest_extra: dict | None = None, dpi=PNG_DPI):
    for sub, fmt in (("pdf", "pdf"), ("svg", "svg"), ("png", "png")):
        out = FIGROOT / "final" / sub / f"{stem}.{fmt}"
        out.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "png":
            fig.savefig(out, format="png", dpi=dpi, bbox_inches="tight")
        else:
            fig.savefig(out, format=fmt, bbox_inches="tight")
    sname, ssha = script_sha()
    man = {
        "figure": stem,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "script": sname, "script_sha256": ssha,
        "sources": _data.provenance_snapshot(),
        "exports": {fmt: f"research/figures/final/{fmt}/{stem}.{fmt}" for fmt in ("pdf", "svg", "png")},
        "png_dpi": dpi,
    }
    if manifest_extra:
        man.update(manifest_extra)
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    (MANIFESTS / f"{stem}_manifest.json").write_text(json.dumps(man, indent=2))
    return man


def save_architecture(fig, stem: str, manifest_extra: dict | None = None):
    for sub, fmt in (("pdf", "pdf"), ("svg", "svg"), ("png", "png")):
        out = FIGROOT / "architecture" / f"{stem}.{fmt}"
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, format=fmt, dpi=PNG_DPI if fmt == "png" else None,
                    bbox_inches="tight")
    sname, ssha = script_sha()
    man = {"figure": stem, "kind": "architecture",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "script": sname, "script_sha256": ssha,
           "sources": [], "note": "hand-drawn vector diagram from source code inspection; no benchmark data"}
    if manifest_extra:
        man.update(manifest_extra)
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    (MANIFESTS / f"{stem}_manifest.json").write_text(json.dumps(man, indent=2))
    return man
