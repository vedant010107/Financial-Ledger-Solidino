"""Generate the visual second brain: a starfield web map and an Obsidian canvas.

Reads the vault in brain/, the ADRs in docs/adr and the skills in .agents/skills, then writes
brain/second-brain.html (opens in any browser, works offline) and brain/second-brain.canvas
(opens in Obsidian). Run with --check in CI to fail when the generated files are stale.
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "brain"
TEMPLATE = Path(__file__).resolve().parent / "brain_map_template.html"
LINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
VAULT_LINK = re.compile(r"\]\((?:\.\./)*brain/[a-z]+/([a-z0-9-]+)\.md\)")
REQUIREMENT = re.compile(r"\b(?:FR|NFR|IR|SK|AC|BR|TQ|SE|SB)-\d+(?:\.\d+)?\b")

REQUIREMENT_TITLES = {
    "FR-1": "Wallet initialization", "FR-2": "Idempotent transfers", "FR-3": "Concurrent balance mutability",
    "FR-4": "Immutable audit trail", "FR-5": "Ledger reconciliation",
    "NFR-1": "Response time", "NFR-2": "Bounded contention", "NFR-3": "Exact integer money",
    "NFR-4": "Atomicity and durability", "NFR-5": "Authorization", "NFR-6": "Validation and confidentiality",
    "NFR-7": "Audit integrity", "NFR-8": "Concurrency correctness", "NFR-9": "Maintainability and portability",
    "NFR-10": "Knowledge quality", "NFR-11": "Test isolation and reproducibility",
    "IR-1": "Local database path and loopback", "IR-2": "Administrator secret at startup",
    "IR-3": "Loopback binding only", "IR-4": "Nine API operations", "IR-5": "Strict JSON framing",
    "IR-6": "JSON responses, no-store, nosniff", "IR-7": "Structured errors", "IR-8": "Bearer credentials",
    "IR-9": "Idempotency-Key header", "IR-10": "Busy writer returns 503", "IR-11": "15-second idle timeout",
    "SK-1": "brain-ingest", "SK-2": "brain-refine", "SK-3": "brain-query", "SK-4": "local-check",
    "SK-5": "simulate-transfer",
    "AC-1": "Wallet acceptance", "AC-2": "Retry acceptance", "AC-3": "Race acceptance",
    "AC-4": "Reversal acceptance", "AC-5": "Reconciliation acceptance",
}


def split(text):
    meta = {}
    if text.startswith("---\n") and "\n---\n" in text[4:]:
        header, text = text[4:].split("\n---\n", 1)
        for line in header.splitlines():
            if ": " in line:
                key, value = line.split(": ", 1)
                try:
                    meta[key] = json.loads(value)
                except json.JSONDecodeError:
                    meta[key] = value.strip()
    return meta, text.strip()


def heading(body, fallback):
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def collect():
    nodes, links = {}, []
    kinds = {"inbox": "research", "resources": "resource", "projects": "phase", "areas": "area", "archive": "archive"}
    for path in sorted(VAULT.rglob("*.md")):
        relative = path.relative_to(VAULT)
        if relative.parts[0].startswith("."):
            continue
        meta, body = split(path.read_text(encoding="utf-8"))
        key = path.stem
        kind = {"index": "hub", "log": "log"}.get(key, kinds.get(relative.parts[0], "note"))
        nodes[key] = {
            "id": key, "kind": kind, "title": meta.get("title") or heading(body, key),
            "vault": relative.as_posix(), "path": ("brain/" + relative.as_posix()),
            "folder": relative.parts[0] if len(relative.parts) > 1 else "root",
            "owner": meta.get("owner"), "verified": meta.get("verified_by"), "issue": meta.get("issue"),
            "summary": meta.get("summary", ""), "sources": meta.get("sources", []),
            "requirements": meta.get("requirements", []), "body": body,
        }
    for path in sorted((ROOT / "docs/adr").glob("*.md")):
        meta, body = split(path.read_text(encoding="utf-8"))
        key = "adr-" + path.stem.split("-", 1)[0]
        status = re.search(r"\*\*Status:\*\*\s*([^\n(]+)", body)
        nodes[key] = {"id": key, "kind": "adr", "title": heading(body, key), "vault": None,
                      "path": path.relative_to(ROOT).as_posix(), "folder": "docs/adr",
                      "summary": status[1].strip() if status else "", "requirements": [], "body": body}
    for path in sorted((ROOT / ".agents/skills").glob("*/SKILL.md")):
        meta, body = split(path.read_text(encoding="utf-8"))
        key = "skill-" + path.parent.name
        nodes[key] = {"id": key, "kind": "skill", "title": meta.get("name", path.parent.name), "vault": None,
                      "path": path.relative_to(ROOT).as_posix(), "folder": ".agents/skills",
                      "summary": meta.get("description", ""), "requirements": [], "body": body}
    seen = set()

    def connect(source, target, kind):
        pair = (source, target, kind) if kind == "requirement" else (*sorted((source, target)), kind)
        if source != target and pair not in seen:
            seen.add(pair)
            links.append({"source": source, "target": target, "kind": kind})

    requirements = {}
    for node in list(nodes.values()):
        for target in LINK.findall(node["body"]) + VAULT_LINK.findall(node["body"]):
            if target in nodes:
                connect(node["id"], target, "link")
        found = list(dict.fromkeys(list(node.get("requirements") or []) + REQUIREMENT.findall(node["body"])))
        node["requirements"] = found
        for requirement in found:
            requirements.setdefault(requirement, []).append(node["id"])
    for requirement in sorted(requirements, key=lambda r: (r.split("-")[0], int(float(r.split("-")[1])))):
        key = "req-" + requirement
        nodes[key] = {"id": key, "kind": "requirement", "title": requirement,
                      "summary": REQUIREMENT_TITLES.get(requirement, "Requirement in the reviewed SRS"),
                      "vault": None, "path": "docs/requirements/Financial-Ledger-SRS-Final-Corrected_new-Reviewed.pdf",
                      "folder": "SRS", "requirements": [], "body": ""}
        for source in requirements[requirement]:
            connect(source, key, "requirement")
    for node in nodes.values():
        node["degree"] = sum(node["id"] in (link["source"], link["target"]) for link in links)
    return list(nodes.values()), links


def canvas(nodes, links):
    placed, by_id = [], {n["id"]: n for n in nodes}
    colors = {"hub": "3", "phase": "2", "research": "5", "resource": "6", "log": "3", "adr": "1", "skill": "4"}

    def ring(items, radius, start=-math.pi / 2, spread=2 * math.pi):
        step = spread / max(len(items), 1)
        for i, node in enumerate(items):
            angle = start + step * (i + 0.5 if spread < 2 * math.pi else i)
            yield node, round(radius * math.cos(angle)), round(radius * math.sin(angle))

    def add(node, x, y, width, height):
        entry = {"id": node["id"], "x": x - width // 2, "y": y - height // 2, "width": width, "height": height}
        if node.get("vault"):
            entry.update(type="file", file=node["vault"])
        else:
            label = node["title"] if node["kind"] != "requirement" else f"{node['title']}"
            entry.update(type="text", text=f"### {label}\n{node['summary']}\n\n`{node['path']}`")
        if node["kind"] in colors:
            entry["color"] = colors[node["kind"]]
        placed.append(entry)

    kind = lambda k: [n for n in nodes if n["kind"] == k]
    for node in kind("hub"):
        add(node, 0, 0, 560, 420)
    for node, x, y in ring(kind("resource") + kind("log"), 760, -math.pi / 2 - 0.8, 1.6):
        add(node, x, y, 420, 260)
    for node, x, y in ring(kind("phase"), 1250, math.pi * 0.1, math.pi * 0.8):
        add(node, x, y, 460, 300)
    research = sorted(kind("research"), key=lambda n: (n.get("issue") or 9, n["id"]))
    for node, x, y in ring(research, 1500, math.pi * 1.0, math.pi * 1.0):
        add(node, x, y, 420, 280)
    for node, x, y in ring(kind("adr") + kind("skill"), 2350, math.pi * 0.05, math.pi * 0.9):
        add(node, x, y, 380, 200)
    core = [n for n in kind("requirement") if n["title"].startswith(("FR-", "NFR-"))]
    for node, x, y in ring(core, 2550, math.pi * 1.0, math.pi * 1.0):
        add(node, x, y, 280, 140)
    ids = {entry["id"] for entry in placed}
    edges = []
    for i, link in enumerate(links):
        if link["source"] in ids and link["target"] in ids:
            edge = {"id": f"e{i}", "fromNode": link["source"], "toNode": link["target"]}
            if link["kind"] == "requirement":
                edge["color"] = "6"
            edges.append(edge)
    assert all(by_id[e["id"]] for e in placed)
    return {"nodes": placed, "edges": edges}


def render(nodes, links):
    data = json.dumps({"nodes": nodes, "links": links}, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__BRAIN_DATA__*/null", data)
    board = json.dumps(canvas(nodes, links), ensure_ascii=False, indent="\t") + "\n"
    return {VAULT / "second-brain.html": html, VAULT / "second-brain.canvas": board}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the generated files are out of date")
    args = parser.parse_args()
    nodes, links = collect()
    outputs = render(nodes, links)
    stale = [p for p, text in outputs.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    if args.check:
        if stale:
            sys.exit("Stale visual brain, run python tools/brain_map.py: " + ", ".join(p.name for p in stale))
    else:
        for path in stale:
            path.write_text(outputs[path], encoding="utf-8", newline="\n")
    counts = {}
    for node in nodes:
        counts[node["kind"]] = counts.get(node["kind"], 0) + 1
    print(f"Visual brain: {len(nodes)} nodes, {len(links)} links "
          + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    main()
