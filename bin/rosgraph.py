"""Offline interactive Citation Graph & Read-Only Derived Obsidian Vault exporter (`C140`, `E160`).

Builds an interactive zero-CDN HTML5 Canvas citation graph (`literature/CITATION_GRAPH.html` +
`literature/CITATION_GRAPH.json`) and/or a read-only derived Obsidian vault
(`literature/obsidian_vault/`) directly from Git-tracked project ledgers (`refs/refs.bib`,
`ledgers/REF_VERIFICATION.csv`, `ledgers/SNOWBALL_CANDIDATES.csv`, `ledgers/SCREENING_LOG.csv`,
`literature/CLAIM_SUPPORT.csv`).

Git CSV/Markdown ledgers remain the single source of truth; every derived view records SHA-256
digests of all source ledgers and is audited by `rosctl check graph-sync`.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import rosbase
import rosrefs

GRAPH_JSON_REL = "literature/CITATION_GRAPH.json"
GRAPH_HTML_REL = "literature/CITATION_GRAPH.html"
OBSIDIAN_DIR_REL = "literature/obsidian_vault"
OBSIDIAN_MANIFEST_NAME = ".obsidian-manifest.json"
SOURCE_LEDGERS = (
    "refs/refs.bib",
    "ledgers/REF_VERIFICATION.csv",
    "ledgers/SNOWBALL_CANDIDATES.csv",
    "ledgers/SCREENING_LOG.csv",
    "literature/CLAIM_SUPPORT.csv",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_slug(text: str, maxlen: int = 64) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", str(text or "")).strip("._-")
    return (s or "item")[:maxlen]


def _safe_json_for_script(obj: object) -> str:
    """Serialize JSON safely for inline <script> embedding (neutralizes </script>, HTML tags, & U+2028/2029)."""
    raw = json.dumps(obj, ensure_ascii=True)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def source_ledger_digests(root: Path) -> Dict[str, str]:
    digests: Dict[str, str] = {}
    for rel in SOURCE_LEDGERS:
        p = root / rel
        if p.is_file():
            digests[rel] = _sha256_file(p)
    return digests


def _load_bib(root: Path) -> Dict[str, Dict[str, str]]:
    bib = root / "refs/refs.bib"
    if not bib.is_file():
        return {}
    text = bib.read_text(encoding="utf-8", errors="replace")
    out: Dict[str, Dict[str, str]] = {}
    for m in rosbase.BIB_ENTRY_RE.finditer(text):
        key = m.group(2).strip()
        f = rosrefs.bib_fields(m.group(3))
        f["doi_norm"] = rosrefs.norm_doi(f.get("doi", "")) if f.get("doi") else ""
        out[key] = f
    return out


def _access_level(root: Path, key: str) -> str:
    txt = root / "literature/text" / f"{key}.txt"
    if not txt.is_file():
        return "none"
    first = txt.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
    if first and first[0].upper().startswith("ACCESS:"):
        return first[0].split(":", 1)[1].strip().lower()
    return "unknown"


def build_citation_graph(root: Path) -> Dict[str, object]:
    """Assemble canonical nodes, edges, claim bindings, and source-ledger SHA-256 digests."""
    bib = _load_bib(root)
    ver_rows = rosbase.read_csv(root / "ledgers/REF_VERIFICATION.csv")
    ver_by_key = {(r.get("citekey") or "").strip(): r for r in ver_rows if r.get("citekey")}
    snow_rows = rosbase.read_csv(root / "ledgers/SNOWBALL_CANDIDATES.csv")
    screen_rows = rosbase.read_csv(root / "ledgers/SCREENING_LOG.csv")
    claim_rows = rosbase.read_csv(root / "literature/CLAIM_SUPPORT.csv")

    claims_by_key: Dict[str, List[Dict[str, str]]] = {}
    for cr in claim_rows:
        ck = (cr.get("citekey") or "").strip().lstrip("@")
        if ck:
            claims_by_key.setdefault(ck, []).append({
                "claim_id": (cr.get("claim_id") or "").strip(),
                "locator": (cr.get("page_or_section") or cr.get("locator") or "").strip(),
                "quote": (cr.get("quote") or cr.get("verbatim_quote") or "")[:240],
                "level": (cr.get("support_level") or cr.get("stance") or "").strip(),
            })

    nodes_by_id: Dict[str, Dict[str, object]] = {}
    doi_to_id: Dict[str, str] = {}

    def _upsert(node_id: str, patch: Dict[str, object]) -> Dict[str, object]:
        cur = nodes_by_id.get(node_id)
        if cur is None:
            cur = {
                "id": node_id, "citekey": "", "doi": "", "title": "", "authors": "", "year": "",
                "venue": "", "citations": 0, "seed_hits": 0, "status": "candidate",
                "verification_status": "unverified", "is_retracted": "unknown",
                "screening_decision": "", "evidence_tier": "", "access": "none", "claims": [],
            }
            nodes_by_id[node_id] = cur
        for k, v in patch.items():
            if v not in ("", None, 0, []) or k in {"status", "verification_status", "is_retracted"}:
                if k in {"citations", "seed_hits"}:
                    cur[k] = max(int(cur.get(k) or 0), int(v or 0))
                elif k == "claims":
                    cur[k] = v
                else:
                    cur[k] = v
        if cur["doi"]:
            doi_to_id[str(cur["doi"]).lower()] = node_id
        return cur

    # 1. Seed from refs/refs.bib + REF_VERIFICATION.csv
    for key, f in sorted(bib.items()):
        vrow = ver_by_key.get(key, {})
        vstat = (vrow.get("status") or "unverified").strip().lower()
        retracted = (vrow.get("is_retracted") or "unknown").strip().lower()
        if retracted == "yes" or vstat == "retracted":
            status = "retracted"
        elif vstat in rosrefs.OK_STATUSES:
            status = "verified"
        elif vstat == "unverified":
            status = "unverified"
        else:
            status = "failed"
        doi = f.get("doi_norm", "")
        nid = f"@{key}"
        _upsert(nid, {
            "citekey": key,
            "doi": doi,
            "title": f.get("title", "") or vrow.get("registered_title", ""),
            "authors": f.get("author", ""),
            "year": f.get("year", ""),
            "venue": f.get("journal", "") or f.get("booktitle", ""),
            "status": status,
            "verification_status": vstat,
            "is_retracted": retracted,
            "access": _access_level(root, key),
            "claims": claims_by_key.get(key, []),
        })

    # 2. Enrich with SCREENING_LOG.csv
    for sr in screen_rows:
        doi = rosrefs.norm_doi(sr.get("doi", "")) if sr.get("doi") else ""
        nid = doi_to_id.get(doi) if doi else None
        if not nid:
            rid = (sr.get("record_id") or "").strip() or _safe_slug(sr.get("title", ""))
            nid = f"doi:{doi}" if doi else f"rec:{rid}"
        dec = (sr.get("decision") or "pending").strip().lower()
        existing = nodes_by_id.get(nid)
        next_status = existing["status"] if existing and existing["status"] in {"verified", "retracted", "failed"} else dec
        _upsert(nid, {
            "doi": doi,
            "title": sr.get("title", ""),
            "authors": sr.get("authors", ""),
            "year": sr.get("year", ""),
            "venue": sr.get("venue", ""),
            "citations": int(sr.get("citations") or 0) if str(sr.get("citations") or "").isdigit() else 0,
            "status": next_status,
            "screening_decision": dec,
            "evidence_tier": (sr.get("evidence_tier") or "").strip(),
        })

    # 3. Enrich with SNOWBALL_CANDIDATES.csv and build citation edges
    edges: List[Dict[str, str]] = []
    seen_edges: set = set()
    for sn in snow_rows:
        doi = rosrefs.norm_doi(sn.get("doi", "")) if sn.get("doi") else ""
        nid = doi_to_id.get(doi) if doi else None
        if not nid:
            nid = f"doi:{doi}" if doi else f"snow:{_safe_slug(sn.get('title', ''))}"
        hits = int(sn.get("seed_hits") or 1) if str(sn.get("seed_hits") or "").isdigit() else 1
        cites = int(sn.get("citations") or 0) if str(sn.get("citations") or "").isdigit() else 0
        existing = nodes_by_id.get(nid)
        cur_status = existing["status"] if existing else "candidate"
        _upsert(nid, {
            "doi": doi,
            "title": sn.get("title", ""),
            "authors": sn.get("authors", ""),
            "year": sn.get("year", ""),
            "venue": sn.get("venue", ""),
            "citations": cites,
            "seed_hits": hits,
            "status": cur_status,
        })
        direction = (sn.get("direction") or "both").strip().lower()
        for raw_seed in re.split(r"[;,|\s]+", sn.get("seed_dois") or ""):
            sd = rosrefs.norm_doi(raw_seed) if raw_seed.strip() else ""
            if not sd:
                continue
            sid = doi_to_id.get(sd)
            if not sid:
                sid = f"doi:{sd}"
                _upsert(sid, {"doi": sd, "title": f"Seed DOI {sd}", "status": "seed"})
            if sid == nid:
                continue
            src_id, dst_id = (nid, sid) if direction == "citing" else (sid, nid)
            ek = (src_id, dst_id, direction)
            if ek not in seen_edges:
                seen_edges.add(ek)
                edges.append({"source": src_id, "target": dst_id, "direction": direction})

    nodes = sorted(
        nodes_by_id.values(),
        key=lambda n: (-int(n.get("seed_hits") or 0), -int(n.get("citations") or 0), str(n.get("id") or "")),
    )
    summary = {
        "node_count": len(nodes),
        "edge_count": len(edges),
        "verified_count": sum(1 for n in nodes if n["status"] == "verified"),
        "retracted_count": sum(1 for n in nodes if n["status"] == "retracted"),
        "included_count": sum(1 for n in nodes if n["screening_decision"] == "include"),
        "excluded_count": sum(1 for n in nodes if n["screening_decision"] == "exclude"),
        "pending_count": sum(1 for n in nodes if n["screening_decision"] == "pending"),
    }
    return {
        "generated_utc": _now_utc(),
        "source_digests": source_ledger_digests(root),
        "summary": summary,
        "nodes": nodes,
        "edges": edges,
    }


def render_graph_html(graph: Dict[str, object]) -> str:
    """Render a 100% offline, zero-CDN, XSS-safe interactive HTML5 Canvas citation graph."""
    payload = _safe_json_for_script(graph)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Q1 Research OS — Citation Graph (Offline)</title>
<style>
  :root {{ --bg:#0f172a; --panel:#1e293b; --fg:#e2e8f0; --muted:#94a3b8; --border:#334155; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--fg); display:flex; height:100vh; overflow:hidden; }}
  #sidebar {{ width:340px; background:var(--panel); border-right:1px solid var(--border); padding:14px; overflow-y:auto; display:flex; flex-direction:column; gap:10px; }}
  #main {{ flex:1; position:relative; }}
  canvas {{ width:100%; height:100%; display:block; cursor:grab; }}
  h1 {{ font-size:16px; margin:0; }}
  .muted {{ color:var(--muted); font-size:12px; }}
  input[type=search] {{ width:100%; padding:7px 9px; border-radius:6px; border:1px solid var(--border); background:#0f172a; color:var(--fg); }}
  .filters {{ display:flex; flex-wrap:wrap; gap:5px; }}
  .btn {{ padding:4px 8px; border-radius:6px; border:1px solid var(--border); background:#0f172a; color:var(--fg); font-size:12px; cursor:pointer; }}
  .btn.active {{ background:#2563eb; border-color:#3b82f6; }}
  .card {{ background:#0f172a; border:1px solid var(--border); border-radius:8px; padding:10px; font-size:13px; }}
  .badge {{ display:inline-block; padding:2px 6px; border-radius:4px; font-size:11px; font-weight:600; }}
  .quote {{ border-left:2px solid #38bdf8; padding-left:8px; margin:6px 0; font-size:12px; color:#cbd5e1; }}
</style>
</head>
<body>
<aside id="sidebar">
  <h1>Q1 Research OS — Citation Graph</h1>
  <div id="stats" class="muted"></div>
  <input id="q" type="search" placeholder="Filter by title, DOI, citekey, year...">
  <div id="filters" class="filters"></div>
  <div id="inspector" class="card"><div class="muted">Click any node to inspect verified metadata, screening decision, and verbatim CLAIM_SUPPORT quotes.</div></div>
</aside>
<main id="main"><canvas id="cv"></canvas></main>
<script>
const GRAPH = {payload};
const COLORS = {{ verified:"#22c55e", include:"#38bdf8", seed:"#a855f7", pending:"#eab308", candidate:"#64748b", exclude:"#475569", unverified:"#f97316", failed:"#ef4444", retracted:"#dc2626" }};
const cv = document.getElementById("cv"), ctx = cv.getContext("2d");
const statsEl = document.getElementById("stats"), qEl = document.getElementById("q"), fEl = document.getElementById("filters"), inspEl = document.getElementById("inspector");
let statusFilter = "all", selected = null, drag = null, pan = {{x:0,y:0}}, zoom = 1;
const nodes = GRAPH.nodes.map((n, i) => {{
  const a = (i / Math.max(1, GRAPH.nodes.length)) * Math.PI * 2;
  const r = 120 + (i % 5) * 45;
  return Object.assign({{}}, n, {{ x: 420 + Math.cos(a)*r, y: 300 + Math.sin(a)*r, vx:0, vy:0, rad: Math.min(22, 7 + Math.sqrt((n.seed_hits||0)*4 + Math.log10((n.citations||0)+1)*3)) }});
}});
const byId = Object.fromEntries(nodes.map(n => [n.id, n]));
const edges = GRAPH.edges.filter(e => byId[e.source] && byId[e.target]);
statsEl.textContent = GRAPH.summary.node_count + " nodes, " + GRAPH.summary.edge_count + " edges, " + GRAPH.summary.verified_count + " verified, " + GRAPH.summary.retracted_count + " retracted (derived read-only view)";
["all","verified","include","pending","exclude","retracted","failed","candidate"].forEach(st => {{
  const b = document.createElement("button"); b.className = "btn" + (st==="all"?" active":""); b.textContent = st;
  b.onclick = () => {{ statusFilter = st; document.querySelectorAll("#filters .btn").forEach(x=>x.classList.remove("active")); b.classList.add("active"); draw(); }};
  fEl.appendChild(b);
}});
function visible(n) {{
  if (statusFilter !== "all" && n.status !== statusFilter && n.screening_decision !== statusFilter) return false;
  const term = qEl.value.trim().toLowerCase();
  if (!term) return true;
  return [n.id, n.citekey, n.doi, n.title, n.year, n.venue].join(" ").toLowerCase().includes(term);
}}
function showNode(n) {{
  selected = n;
  inspEl.textContent = "";
  const add = (tag, text, cls) => {{ const el = document.createElement(tag); if (cls) el.className = cls; el.textContent = text; inspEl.appendChild(el); return el; }};
  add("div", n.title || n.id).style.fontWeight = "600";
  const b = add("span", n.status + (n.screening_decision ? " / " + n.screening_decision : ""), "badge");
  b.style.background = COLORS[n.status] || "#475569"; b.style.color = "#0f172a"; b.style.margin = "6px 0";
  add("div", "ID: " + n.id, "muted");
  add("div", "DOI: " + (n.doi || "none"), "muted");
  add("div", "Year: " + (n.year || "n.d.") + " | Venue: " + (n.venue || "-"), "muted");
  add("div", "Citations: " + (n.citations||0) + " | Co-citation seed hits: " + (n.seed_hits||0) + " | Access: " + (n.access||"none"), "muted");
  add("div", "Retracted: " + (n.is_retracted || "unknown") + " | Tier: " + (n.evidence_tier || "-"), "muted");
  if (n.claims && n.claims.length) {{
    add("div", "Claim support quotes (" + n.claims.length + "):").style.marginTop = "8px";
    n.claims.forEach(c => add("div", "[" + (c.claim_id||"?") + " " + (c.locator||"") + "] " + (c.quote||""), "quote"));
  }}
}}
function resize() {{ cv.width = cv.clientWidth; cv.height = cv.clientHeight; draw(); }}
window.addEventListener("resize", resize); qEl.addEventListener("input", draw);
function step() {{
  for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {{
    const a = nodes[i], b = nodes[j], dx = b.x - a.x, dy = b.y - a.y, d2 = dx*dx + dy*dy + 1;
    const f = 900 / d2, d = Math.sqrt(d2);
    a.vx -= (dx/d)*f; a.vy -= (dy/d)*f; b.vx += (dx/d)*f; b.vy += (dy/d)*f;
  }}
  edges.forEach(e => {{
    const a = byId[e.source], b = byId[e.target], dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx*dx + dy*dy) + 0.1;
    const f = (d - 120) * 0.015;
    a.vx += (dx/d)*f; a.vy += (dy/d)*f; b.vx -= (dx/d)*f; b.vy -= (dy/d)*f;
  }});
  nodes.forEach(n => {{ if (n !== drag) {{ n.vx *= 0.84; n.vy *= 0.84; n.x += n.vx; n.y += n.vy; }} }});
}}
function draw() {{
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.save(); ctx.translate(pan.x, pan.y); ctx.scale(zoom, zoom);
  ctx.strokeStyle = "rgba(148,163,184,0.35)"; ctx.lineWidth = 1.2;
  edges.forEach(e => {{
    const a = byId[e.source], b = byId[e.target];
    if (!visible(a) || !visible(b)) return;
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
  }});
  nodes.forEach(n => {{
    if (!visible(n)) return;
    ctx.beginPath(); ctx.arc(n.x, n.y, n.rad, 0, Math.PI*2);
    ctx.fillStyle = COLORS[n.status] || "#64748b"; ctx.fill();
    if (selected === n) {{ ctx.lineWidth = 2.5; ctx.strokeStyle = "#f8fafc"; ctx.stroke(); }}
    ctx.fillStyle = "#e2e8f0"; ctx.font = "11px system-ui,sans-serif";
    ctx.fillText((n.citekey || n.id).slice(0, 22), n.x + n.rad + 4, n.y + 4);
  }});
  ctx.restore();
}}
function toWorld(ev) {{ const r = cv.getBoundingClientRect(); return {{ x:(ev.clientX - r.left - pan.x)/zoom, y:(ev.clientY - r.top - pan.y)/zoom }}; }}
cv.addEventListener("mousedown", ev => {{
  const p = toWorld(ev);
  const hit = nodes.find(n => visible(n) && Math.hypot(n.x - p.x, n.y - p.y) <= n.rad + 4);
  if (hit) {{ drag = hit; showNode(hit); draw(); }}
}});
window.addEventListener("mousemove", ev => {{ if (drag) {{ const p = toWorld(ev); drag.x = p.x; drag.y = p.y; draw(); }} }});
window.addEventListener("mouseup", () => {{ drag = null; }});
cv.addEventListener("wheel", ev => {{ ev.preventDefault(); zoom = Math.max(0.3, Math.min(3.0, zoom * (ev.deltaY < 0 ? 1.1 : 0.9))); draw(); }}, {{passive:false}});
resize();
for (let k = 0; k < 90; k++) step();
draw();
</script>
</body>
</html>
"""


def write_citation_graph(root: Path, out_html: Optional[Path] = None) -> Dict[str, object]:
    """Generate literature/CITATION_GRAPH.json + self-contained offline interactive HTML graph."""
    resolved_root = root.resolve()
    html_path = (resolved_root / GRAPH_HTML_REL).resolve() if out_html is None else Path(out_html).resolve()
    if resolved_root not in html_path.parents:
        raise ValueError(f"refused graph output path outside project root: {html_path}")
    json_path = html_path.with_suffix(".json")
    html_path.parent.mkdir(parents=True, exist_ok=True)
    graph = build_citation_graph(root)
    json_path.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    html_path.write_text(render_graph_html(graph), encoding="utf-8")
    return {
        "html": html_path.relative_to(resolved_root).as_posix(),
        "json": json_path.relative_to(resolved_root).as_posix(),
        "summary": graph["summary"],
        "source_digests": graph["source_digests"],
    }


def _yaml_str(val: object) -> str:
    return json.dumps(str(val or ""), ensure_ascii=False)


def export_obsidian_vault(root: Path, out_dir: Optional[Path] = None) -> Dict[str, object]:
    """Export a read-only derived Obsidian vault with YAML frontmatter, wikilinks, and SHA-256 manifest."""
    resolved_root = root.resolve()
    vault = (resolved_root / OBSIDIAN_DIR_REL).resolve() if out_dir is None else Path(out_dir).expanduser().resolve()
    if out_dir is None and resolved_root not in vault.parents:
        raise ValueError("refused obsidian vault outside project root")
    papers_dir = vault / "papers"
    concepts_dir = vault / "concepts"
    papers_dir.mkdir(parents=True, exist_ok=True)
    concepts_dir.mkdir(parents=True, exist_ok=True)

    # Clear previously generated notes inside papers/ and concepts/ so removed entries never linger.
    for sub in (papers_dir, concepts_dir):
        for old in sub.glob("*.md"):
            if not old.is_symlink():
                old.unlink()

    graph = build_citation_graph(root)
    nodes: List[Dict[str, object]] = list(graph["nodes"])
    edges: List[Dict[str, str]] = list(graph["edges"])

    note_stem: Dict[str, str] = {}
    used_stems: set = set()
    for n in nodes:
        base = _safe_slug(str(n.get("citekey") or n.get("id") or "paper"), maxlen=60)
        cand = base
        idx = 2
        while cand in used_stems:
            cand = f"{base}_{idx}"
            idx += 1
        used_stems.add(cand)
        note_stem[str(n["id"])] = cand

    neighbors_out: Dict[str, List[str]] = {}
    neighbors_in: Dict[str, List[str]] = {}
    for e in edges:
        neighbors_out.setdefault(e["source"], []).append(e["target"])
        neighbors_in.setdefault(e["target"], []).append(e["source"])

    concepts: Dict[str, List[str]] = {}
    written_files: List[Path] = []
    retracted_keys: List[str] = []

    for n in nodes:
        nid = str(n["id"])
        stem = note_stem[nid]
        if n["status"] == "retracted":
            retracted_keys.append(str(n.get("citekey") or nid))
        tags = [f"status/{_safe_slug(n['status'], 24)}"]
        if n.get("evidence_tier"):
            tier_slug = _safe_slug(n["evidence_tier"], 32)
            tags.append(f"tier/{tier_slug}")
            concepts.setdefault(f"tier_{tier_slug}", []).append(stem)
        if n.get("screening_decision"):
            dec_slug = _safe_slug(n["screening_decision"], 24)
            tags.append(f"screening/{dec_slug}")
            concepts.setdefault(f"screening_{dec_slug}", []).append(stem)
        if n.get("year") and str(n["year"]).isdigit():
            concepts.setdefault(f"year_{n['year']}", []).append(stem)

        lines = [
            "---",
            "derived_read_only: true",
            f"id: {_yaml_str(nid)}",
            f"citekey: {_yaml_str(n.get('citekey'))}",
            f"doi: {_yaml_str(n.get('doi'))}",
            f"title: {_yaml_str(n.get('title'))}",
            f"year: {_yaml_str(n.get('year'))}",
            f"venue: {_yaml_str(n.get('venue'))}",
            f"status: {_yaml_str(n.get('status'))}",
            f"verification_status: {_yaml_str(n.get('verification_status'))}",
            f"is_retracted: {_yaml_str(n.get('is_retracted'))}",
            f"screening_decision: {_yaml_str(n.get('screening_decision'))}",
            f"evidence_tier: {_yaml_str(n.get('evidence_tier'))}",
            f"access: {_yaml_str(n.get('access'))}",
            f"citations: {int(n.get('citations') or 0)}",
            f"seed_hits: {int(n.get('seed_hits') or 0)}",
            "tags: [" + ", ".join(_yaml_str(t) for t in tags) + "]",
            "---",
            "",
            f"# {n.get('title') or nid}",
            "",
            "> **DERIVED READ-ONLY VIEW** — Generated from Git-tracked Q1 Research OS ledgers. "
            "Edit the canonical ledgers and re-run `rosctl export-obsidian` instead of editing this note directly.",
            "",
            f"- **DOI:** `{n.get('doi') or 'none'}`",
            f"- **Verification:** `{n.get('verification_status')}` (retracted: `{n.get('is_retracted')}`)",
            f"- **Access:** `{n.get('access')}` | **Screening:** `{n.get('screening_decision') or '-'}`",
            "",
        ]
        if n.get("claims"):
            lines.append("## Verbatim Claim Support (`literature/CLAIM_SUPPORT.csv`)")
            for c in n["claims"]:
                lines.append(f"- **[{c.get('claim_id') or '?'} | {c.get('locator') or '-'} | {c.get('level') or '-'}]** \"{c.get('quote') or ''}\"")
            lines.append("")
        outs = [note_stem[t] for t in neighbors_out.get(nid, []) if t in note_stem]
        ins = [note_stem[s] for s in neighbors_in.get(nid, []) if s in note_stem]
        if outs or ins:
            lines.append("## Citation Links")
            for target in outs:
                lines.append(f"- Cites / linked to: [[papers/{target}]]")
            for src in ins:
                lines.append(f"- Cited by: [[papers/{src}]]")
            lines.append("")
        pfile = papers_dir / f"{stem}.md"
        pfile.write_text("\n".join(lines), encoding="utf-8")
        written_files.append(pfile)

    for cname, stems in sorted(concepts.items()):
        clines = [
            "---",
            "derived_read_only: true",
            f"concept: {_yaml_str(cname)}",
            "---",
            "",
            f"# Concept Hub: `{cname}`",
            "",
            f"Papers ({len(stems)}):",
            "",
        ] + [f"- [[papers/{st}]]" for st in sorted(set(stems))]
        cfile = concepts_dir / f"{cname}.md"
        cfile.write_text("\n".join(clines) + "\n", encoding="utf-8")
        written_files.append(cfile)

    idx_lines = [
        "---",
        "derived_read_only: true",
        f"generated_utc: {_yaml_str(graph['generated_utc'])}",
        "---",
        "",
        "# Q1 Research OS — Derived Obsidian Literature Vault",
        "",
        "> **DERIVED READ-ONLY VIEW** — Single source of truth remains Git-tracked `refs/` and `ledgers/`.",
        "",
        "## Summary",
        f"- **Nodes:** {graph['summary']['node_count']} | **Edges:** {graph['summary']['edge_count']}",
        f"- **Verified:** {graph['summary']['verified_count']} | **Retracted:** {graph['summary']['retracted_count']}",
        f"- **Screening:** include={graph['summary']['included_count']}, exclude={graph['summary']['excluded_count']}, pending={graph['summary']['pending_count']}",
        "",
        "## Papers",
    ] + [f"- [[papers/{note_stem[str(n['id'])]}]] (`{n['status']}`)" for n in nodes] + [
        "",
        "## Concept Hubs",
    ] + [f"- [[concepts/{c}]] ({len(set(st))})" for c, st in sorted(concepts.items())]
    idx_file = vault / "00_INDEX.md"
    idx_file.write_text("\n".join(idx_lines) + "\n", encoding="utf-8")
    written_files.append(idx_file)

    file_hashes = {f.relative_to(vault).as_posix(): _sha256_file(f) for f in sorted(written_files)}
    manifest = {
        "derived_read_only": True,
        "generated_utc": graph["generated_utc"],
        "source_digests": graph["source_digests"],
        "retracted_keys": sorted(retracted_keys),
        "files": file_hashes,
    }
    mpath = vault / OBSIDIAN_MANIFEST_NAME
    mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "vault_dir": str(vault),
        "papers": len(nodes),
        "concepts": len(concepts),
        "manifest": str(mpath),
        "source_digests": graph["source_digests"],
    }


def check_graph_sync(root: Path, rep: Optional[rosbase.Report] = None) -> rosbase.Report:
    """Verify derived citation graph & Obsidian vault match live Git ledgers (no stale/tampered views) [C140, E160]."""
    rep = rep or rosbase.Report("graph-sync")
    live = source_ledger_digests(root)
    checked = 0

    gpath = root / GRAPH_JSON_REL
    if gpath.is_file():
        checked += 1
        try:
            data = json.loads(gpath.read_text(encoding="utf-8"))
        except ValueError as exc:
            rep.block(f"[C140, E160] {GRAPH_JSON_REL} is malformed JSON ({exc})")
            data = {}
        if data:
            recorded = data.get("source_digests") or {}
            if recorded != live:
                rep.block(
                    f"[C140, E160] {GRAPH_JSON_REL} is stale relative to current ledgers/refs; "
                    "regenerate via `rosctl graph`"
                )
            for n in data.get("nodes") or []:
                if str(n.get("is_retracted") or "").lower() == "yes" and str(n.get("status") or "").lower() == "verified":
                    rep.block(f"[C140, E160] {GRAPH_JSON_REL} labels retracted paper '{n.get('id')}' as verified")

    mpath = root / OBSIDIAN_DIR_REL / OBSIDIAN_MANIFEST_NAME
    if mpath.is_file():
        checked += 1
        vault = mpath.parent.resolve()
        try:
            mdata = json.loads(mpath.read_text(encoding="utf-8"))
        except ValueError as exc:
            rep.block(f"[C140, E160] {mpath.relative_to(root).as_posix()} is malformed JSON ({exc})")
            mdata = {}
        if mdata:
            if (mdata.get("source_digests") or {}) != live:
                rep.block(
                    f"[C140, E160] {OBSIDIAN_DIR_REL} is stale relative to current ledgers/refs; "
                    "regenerate via `rosctl export-obsidian`"
                )
            for rel, exp_sha in (mdata.get("files") or {}).items():
                fp = (vault / rel).resolve()
                if vault not in fp.parents or not fp.is_file():
                    rep.block(f"[C140, E160] derived Obsidian note missing or escaped vault: {rel}")
                    continue
                if _sha256_file(fp) != exp_sha:
                    rep.block(
                        f"[C140, E160] derived read-only Obsidian note edited directly ({rel}); "
                        "edit Git ledgers and re-run `rosctl export-obsidian`"
                    )

    return rep
