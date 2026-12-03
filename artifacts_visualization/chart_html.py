"""Render a prepared chart payload into one self-contained, offline HTML file.

Chart.js 4.4.7 (MIT) is vendored and inlined, so the file works with no network.
"""
from __future__ import annotations

import html
import json
import re
import time
import uuid
from pathlib import Path

_PKG = Path(__file__).resolve().parent
_TEMPLATE = _PKG / "templates" / "chart_template.html"
_CHARTJS = _PKG / "vendor" / "chart.umd.js"
CHARTS_DIR = _PKG.parent / "charts"


def _js_json(obj) -> str:
    # Safe inside <script>: no "</script>" / "<!--" breakouts, no U+2028/9 line terminators.
    return (
        json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace(" ", "\\u2028")
        .replace(" ", "\\u2029")
    )


def render_html(payload: dict, title: str) -> str:
    tpl = _TEMPLATE.read_text(encoding="utf-8")
    chartjs = _CHARTJS.read_text(encoding="utf-8").replace("</script", "<\\/script")
    tall = payload["type"] == "horizontal_bar" and len(payload["labels"]) > 12
    height = min(900, 40 + 28 * len(payload["labels"])) if tall else 420
    values = {
        "__HTML_TITLE__": html.escape(title or "Chart"),
        "__HEIGHT__": str(height),
        "__JS_TITLE__": _js_json(title or "Chart"),
        "__PAYLOAD__": _js_json(payload),
        "__CHARTJS__": chartjs,
    }
    # One pass, so substituted content (data, library) is never re-scanned for placeholders.
    return re.sub("|".join(values), lambda m: values[m.group(0)], tpl)


def save_chart(payload: dict, title: str, out_dir: Path | None = None) -> tuple[str, str]:
    """Write <out_dir>/chart_<type>_<ts>_<id>.html plus a sidecar .payload.json.

    The sidecar lets a finalized chart be regenerated even after its source dataset
    handle is gone. Returns (html_path, sidecar_path).
    """
    out_dir = out_dir or CHARTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"chart_{payload['type']}_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    html_path = out_dir / f"{stem}.html"
    side_path = out_dir / f"{stem}.payload.json"
    html_path.write_text(render_html(payload, title), encoding="utf-8")
    side_path.write_text(json.dumps({"title": title, "payload": payload}, ensure_ascii=False), encoding="utf-8")
    return str(html_path), str(side_path)


def render_from_sidecar(html_path: str) -> str:
    """Re-render an existing chart's HTML from its sidecar. Returns the new html path."""
    side = Path(html_path).with_suffix(".payload.json")
    spec = json.loads(side.read_text(encoding="utf-8"))
    new_html, _ = save_chart(spec["payload"], spec["title"], Path(html_path).parent)
    return new_html
