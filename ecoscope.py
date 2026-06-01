#!/usr/bin/env python3
"""ecoscope — Multi-project ecosystem explorer.

Scans a directory of projects, detects metadata, finds cross-references,
and generates a narrative-driven HTML guide to the entire ecosystem.

Zero external dependencies. Python 3.6+.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path


# ── category definitions ──────────────────────────────────────────────
# Each category has: id, name, description, keywords to match against

CATEGORIES = [
    {
        "id": "coordination",
        "name": "Coordination & Dependencies",
        "icon": "🔄",
        "desc": "Tools for understanding who waits for whom, tracking dependencies, and avoiding coordination traps.",
        "keywords": ["depchain", "coordination", "trap", "dependency", "blocking", "wait", "graph"],
    },
    {
        "id": "docs",
        "name": "Documentation & Markdown",
        "icon": "📝",
        "desc": "Analyze, validate, index, and cross-reference your documentation.",
        "keywords": ["doc", "md-", "markdown", "ref", "glossary", "synopsis", "health", "index"],
    },
    {
        "id": "code-quality",
        "name": "Code Quality & Analysis",
        "icon": "🔍",
        "desc": "Scan code for issues, check references, validate structure, track patterns.",
        "keywords": ["check", "lint", "rule", "judge", "audit", "verify", "quality", "inspect"],
    },
    {
        "id": "publishing",
        "name": "Publishing & Release",
        "icon": "📦",
        "desc": "Prepare, check, and publish your projects to GitHub or other platforms.",
        "keywords": ["pub", "release", "badge", "publish", "license", "card"],
    },
    {
        "id": "visualization",
        "name": "Visualization & Maps",
        "icon": "🗺️",
        "desc": "Visualize project structures, relationships, and system states.",
        "keywords": ["map", "graph", "viz", "visual", "chart", "dashboard", "gallery", "hub"],
    },
    {
        "id": "logging",
        "name": "Logging & Records",
        "icon": "📋",
        "desc": "Track incidents, risks, logs, and resident activity over time.",
        "keywords": ["log", "risk", "record", "incident", "anomaly", "aftermath"],
    },
]

# Projects known to exist in this workspace with curated descriptions
# (auto-detected projects fall back to reading their README)
KNOWN_PROJECTS = {}  # populated from workspace scan


def detect_project_name(dirpath):
    """Extract project name from pyproject.toml or directory name."""
    pyproject = Path(dirpath) / "pyproject.toml"
    if pyproject.exists():
        content = pyproject.read_text()
        m = re.search(r'^name\s*=\s*["\']([^"\']+)["\']', content, re.MULTILINE)
        if m:
            return m.group(1)
    return Path(dirpath).name


def extract_readme_description(dirpath):
    """Extract first meaningful paragraph from README."""
    for name in ["README.md", "README", "readme.md"]:
        path = Path(dirpath) / name
        if path.exists():
            content = path.read_text()
            # Remove YAML front matter
            content = re.sub(r'^---\n.*?\n---\n', '', content, flags=re.DOTALL)
            # Find first paragraph after the title
            lines = content.split('\n')
            # Skip title line(s)
            started = False
            paragraphs = []
            for line in lines:
                stripped = line.strip()
                if stripped.startswith('# '):
                    started = True
                    continue
                if started and stripped:
                    # Remove bold markers
                    clean = stripped.replace('**', '')
                    if len(clean) > 20:
                        paragraphs.append(clean)
                        if len(paragraphs) >= 2:
                            break
            if paragraphs:
                return ' '.join(paragraphs[:2])
    return ""


def has_tests(dirpath):
    """Check if project has tests."""
    test_dir = Path(dirpath) / "tests"
    if test_dir.is_dir():
        for f in test_dir.iterdir():
            if f.name.startswith("test_") and f.suffix == ".py":
                return True
    return False


def has_license(dirpath):
    """Check if project has a LICENSE file."""
    return (Path(dirpath) / "LICENSE").exists()


def detect_language(dirpath):
    """Detect primary language."""
    scores = {}
    try:
        for f in os.listdir(dirpath):
            if f.endswith('.py'):
                scores['Python'] = scores.get('Python', 0) + 1
            elif f.endswith('.js'):
                scores['JavaScript'] = scores.get('JavaScript', 0) + 1
            elif f.endswith('.html'):
                scores['HTML'] = scores.get('HTML', 0) + 1
            elif f.endswith('.rs'):
                scores['Rust'] = scores.get('Rust', 0) + 1
            elif f.endswith('.go'):
                scores['Go'] = scores.get('Go', 0) + 1
    except PermissionError:
        pass
    if not scores:
        return "Unknown"
    return max(scores, key=scores.get)


def count_files(dirpath):
    """Count source files in the project."""
    count = 0
    try:
        for f in os.listdir(dirpath):
            if f.endswith('.py') or f.endswith('.js') or f.endswith('.html'):
                count += 1
    except PermissionError:
        pass
    return count


def detect_github_url(dirpath):
    """Detect GitHub URL from git remote or pyproject.toml."""
    git_dir = Path(dirpath) / ".git"
    if git_dir.exists():
        config_file = git_dir / "config"
        if config_file.exists():
            content = config_file.read_text()
            m = re.search(r'url\s*=\s*(https://github\.com/[^\s]+)', content)
            if m:
                url = m.group(1)
                if url.endswith('.git'):
                    url = url[:-4]
                return url
    # Check pyproject.toml for URLs
    pyproject = Path(dirpath) / "pyproject.toml"
    if pyproject.exists():
        content = pyproject.read_text()
        m = re.search(r'(https://github\.com/gradence100/[^\s"\'}]+)', content)
        if m:
            return m.group(1)
    return None


def detect_cross_references(dirpath, all_projects):
    """Find cross-references to other projects in README."""
    refs = []
    for name in ["README.md", "README", "readme.md"]:
        path = Path(dirpath) / name
        if path.exists():
            content = path.read_text().lower()
            for proj_name in all_projects:
                if proj_name.lower() in content and proj_name != Path(dirpath).name:
                    refs.append(proj_name)
    return refs


def assign_category(dirpath, proj_name, description):
    """Assign a project to the best matching category."""
    text = f"{os.path.basename(str(dirpath))} {proj_name} {description}".lower()
    scores = []
    for cat in CATEGORIES:
        score = sum(1 for kw in cat["keywords"] if kw in text)
        if score > 0:
            scores.append((score, cat["id"]))
    if scores:
        scores.sort(reverse=True)
        return scores[0][1]
    return "other"


def scan_projects(root_dir):
    """Scan directory for project subdirectories."""
    projects = []
    root = Path(root_dir)
    seen_names = set()

    for entry in sorted(root.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name.startswith('.') or entry.name in ('__pycache__', 'node_modules', 'tests', 'docs'):
            continue
        if entry.name in ('workers', 'temp', 'temp-entry', 'temp-publish', 'publish-backup'):
            continue

        # Check for project markers
        has_readme = (entry / "README.md").exists() or (entry / "README").exists()
        has_pyproject = (entry / "pyproject.toml").exists()
        has_package = (entry / "package.json").exists()

        if not (has_readme or has_pyproject or has_package):
            continue

        proj_name = detect_project_name(entry)
        if proj_name in seen_names:
            continue
        seen_names.add(proj_name)

        description = extract_readme_description(entry)
        lang = detect_language(entry)
        tests = has_tests(entry)
        license_file = has_license(entry)
        files = count_files(entry)
        github = detect_github_url(entry)
        category = assign_category(entry, proj_name, description)

        projects.append({
            "dir": entry.name,
            "name": proj_name,
            "description": description[:200] if description else "",
            "language": lang,
            "has_tests": tests,
            "has_license": license_file,
            "file_count": files,
            "github": github,
            "category": category,
        })

    # Second pass: detect cross-references
    proj_names = [p["name"] for p in projects]
    for p in projects:
        refs = detect_cross_references(Path(root_dir) / p["dir"], proj_names)
        p["cross_refs"] = refs

    return projects


def generate_html(projects, title="Project Ecosystem Explorer"):
    """Generate a self-contained HTML ecosystem guide."""
    
    # Group by category
    by_category = {}
    for cat in CATEGORIES:
        by_category[cat["id"]] = {"info": cat, "projects": []}
    by_category["other"] = {"info": {
        "id": "other", "name": "Other Tools", "icon": "🔧",
        "desc": "Additional utilities that don't fit neatly into a single category."
    }, "projects": []}

    for p in projects:
        cat_id = p["category"]
        if cat_id in by_category:
            by_category[cat_id]["projects"].append(p)
        else:
            by_category["other"]["projects"].append(p)

    # Build stats
    total = len(projects)
    with_tests = sum(1 for p in projects if p["has_tests"])
    with_license = sum(1 for p in projects if p["has_license"])
    with_github = sum(1 for p in projects if p["github"])
    with_desc = sum(1 for p in projects if p["description"])

    # Start building HTML
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
:root {{
    --bg: #0f1117;
    --surface: #1a1d27;
    --border: #30363d;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #58a6ff;
    --green: #3fb950;
    --orange: #d29922;
    --red: #f85149;
    --radius: 12px;
}}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }}
.container {{ max-width: 1100px; margin: 0 auto; padding: 2rem; }}

header {{ text-align: center; padding: 3rem 0; }}
h1 {{ font-size: 2.5rem; font-weight: 700; }}
h1 span {{ color: var(--accent); }}
p.sub {{ color: var(--muted); font-size: 1.1rem; max-width: 650px; margin: 0.75rem auto 0; }}

.stats {{ display: flex; justify-content: center; gap: 2rem; margin: 2rem 0; flex-wrap: wrap; }}
.stat {{ text-align: center; }}
.stat .num {{ font-size: 1.8rem; font-weight: 700; color: var(--accent); }}
.stat .lbl {{ color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; }}

.section {{ margin: 2.5rem 0; }}
.section h2 {{ font-size: 1.5rem; margin-bottom: 0.5rem; }}
.section > p {{ color: var(--muted); margin-bottom: 1.25rem; }}

.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 1rem; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 1.25rem; transition: border-color 0.2s, transform 0.2s; }}
.card:hover {{ border-color: var(--accent); transform: translateY(-2px); }}
.card h3 {{ font-size: 1.1rem; margin-bottom: 0.3rem; }}
.card h3 a {{ color: var(--text); text-decoration: none; }}
.card h3 a:hover {{ color: var(--accent); }}
.card .desc {{ color: var(--muted); font-size: 0.9rem; margin-bottom: 0.6rem; line-height: 1.5; }}
.card .meta {{ display: flex; flex-wrap: wrap; gap: 0.4rem; font-size: 0.8rem; }}
.card .tag {{ padding: 0.1rem 0.5rem; border-radius: 999px; background: rgba(88,166,255,0.1); color: var(--accent); border: 1px solid rgba(88,166,255,0.2); }}
.card .tag.ok {{ background: rgba(63,185,80,0.1); color: var(--green); border-color: rgba(63,185,80,0.2); }}
.card .tag.missing {{ background: rgba(248,81,73,0.1); color: var(--red); border-color: rgba(248,81,73,0.2); }}
.card .tag.lang {{ background: rgba(130,80,220,0.1); color: #b392f0; border-color: rgba(130,80,220,0.2); }}

.refs {{ font-size: 0.8rem; color: var(--muted); margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid var(--border); }}
.refs a {{ color: var(--accent); text-decoration: none; }}

.getting-started {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 1.5rem; margin: 2rem 0; }}
.getting-started h3 {{ margin-bottom: 1rem; }}
.getting-started ul {{ list-style: none; }}
.getting-started li {{ padding: 0.5rem 0; border-bottom: 1px solid var(--border); }}
.getting-started li:last-child {{ border-bottom: none; }}
.getting-started .qs-icon {{ margin-right: 0.5rem; }}

footer {{ text-align: center; padding: 3rem 0; color: var(--muted); font-size: 0.85rem; }}
footer a {{ color: var(--accent); }}

@media (max-width: 640px) {{
    .grid {{ grid-template-columns: 1fr; }}
    h1 {{ font-size: 1.8rem; }}
}}
</style>
</head>
<body>
<div class="container">
<header>
<h1>🔭 <span>{title}</span></h1>
<p class="sub">A curated guide to {total} projects in this workspace. Browse by category, discover relationships, and find the right tool for your task.</p>
<div class="stats">
<div class="stat"><div class="num">{total}</div><div class="lbl">Projects</div></div>
<div class="stat"><div class="num">{with_desc}</div><div class="lbl">With Docs</div></div>
<div class="stat"><div class="num">{with_tests}</div><div class="lbl">With Tests</div></div>
<div class="stat"><div class="num">{with_license}</div><div class="lbl">With License</div></div>
<div class="stat"><div class="num">{with_github}</div><div class="lbl">Published</div></div>
</div>
</header>

<div class="getting-started">
<h3>🚀 Getting Started — What are you looking for?</h3>
<ul>
'''

    # Getting started recommendations
    recommendations = []
    for cat in CATEGORIES:
        cat_projects = by_category.get(cat["id"], {}).get("projects", [])
        if cat_projects:
            first = cat_projects[0]
            rec = f'<li><span class="qs-icon">{cat["icon"]}</span> <strong>{cat["name"]}:</strong> Start with <a href="#{cat["id"]}">{first["name"]}</a> — {cat["desc"]}</li>'
            recommendations.append(rec)

    html += '\n'.join(recommendations)
    html += '''
</ul>
</div>
'''

    # Categories
    for cat in CATEGORIES:
        cat_data = by_category.get(cat["id"], {})
        cat_projects = cat_data.get("projects", [])
        if not cat_projects:
            continue
        html += f'''
<div class="section" id="{cat['id']}">
<h2>{cat['icon']} {cat['name']}</h2>
<p>{cat['desc']}</p>
<div class="grid">
'''
        for p in cat_projects:
            github_link = ''
            if p["github"]:
                github_link = f'<a href="{p["github"]}" target="_blank">GitHub</a>'
            
            tags = []
            tags.append(f'<span class="tag lang">{p["language"]}</span>')
            if p["has_tests"]:
                tags.append('<span class="tag ok">✓ tests</span>')
            else:
                tags.append('<span class="tag missing">no tests</span>')
            if p["has_license"]:
                tags.append('<span class="tag ok">✓ license</span>')
            else:
                tags.append('<span class="tag missing">no license</span>')
            if p["file_count"] > 0:
                tags.append(f'<span class="tag">{p["file_count"]} files</span>')
            
            refs_html = ''
            if p["cross_refs"]:
                ref_links = []
                for ref in p["cross_refs"]:
                    ref_links.append(f'<a href="#">{ref}</a>')
                refs_html = f'<div class="refs">🔗 References: {" · ".join(ref_links)}</div>'

            desc = p["description"] if p["description"] else '<span style="color:var(--muted);font-style:italic">No description yet</span>'

            html += f'''
<div class="card">
<h3>{github_link if github_link else p["name"]}</h3>
<div class="desc">{desc}</div>
<div class="meta">{"".join(tags)}</div>
{refs_html}
</div>
'''
        
        html += '</div></div>'

    # Other category
    other_projects = by_category.get("other", {}).get("projects", [])
    if other_projects:
        html += f'''
<div class="section" id="other">
<h2>🔧 Other Tools</h2>
<p>Additional utilities that don't fit neatly into a single category.</p>
<div class="grid">
'''
        for p in other_projects:
            tags = []
            tags.append(f'<span class="tag lang">{p["language"]}</span>')
            if p["has_tests"]:
                tags.append('<span class="tag ok">✓ tests</span>')
            else:
                tags.append('<span class="tag missing">no tests</span>')
            desc = p["description"] if p["description"] else '<span style="color:var(--muted);font-style:italic">No description yet</span>'
            html += f'''
<div class="card">
<h3>{p["name"]}</h3>
<div class="desc">{desc}</div>
<div class="meta">{"".join(tags)}</div>
</div>
'''
        html += '</div></div>'

    html += f'''
<footer>
<p>Generated by <strong>ecoscope</strong> — {total} projects found. MIT License.</p>
<p><a href="https://github.com/gradence100/ecoscope">View on GitHub</a></p>
</footer>
</div>
</body>
</html>'''
    
    return html


def main():
    parser = argparse.ArgumentParser(
        description="ecoscope — Generate an ecosystem explorer HTML page for a multi-project workspace."
    )
    parser.add_argument(
        "directory", nargs="?", default=".",
        help="Root directory containing project subdirectories (default: current directory)"
    )
    parser.add_argument(
        "-o", "--output", default="ecosystem.html",
        help="Output HTML file (default: ecosystem.html)"
    )
    parser.add_argument(
        "--title", default="Project Ecosystem Explorer",
        help="Title for the HTML page"
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Output project data as JSON instead of generating HTML"
    )
    args = parser.parse_args()

    if not os.path.isdir(args.directory):
        print(f"Error: {args.directory} is not a directory", file=sys.stderr)
        sys.exit(1)

    projects = scan_projects(args.directory)

    if args.json:
        print(json.dumps(projects, indent=2))
        return

    html = generate_html(projects, title=args.title)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"ecoscope: Found {len(projects)} projects in '{args.directory}'")
    print(f"ecoscope: Generated {args.output} ({os.path.getsize(args.output)} bytes)")


if __name__ == "__main__":
    main()
