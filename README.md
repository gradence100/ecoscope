# ecoscope 🔭

**Explore your multi-project ecosystem — see what exists, how projects relate, and where to start.**

ecoscope scans a directory of project subdirectories, detects metadata (language, tests, license), finds cross-references in READMEs, and generates a beautiful single-page HTML guide to your entire project ecosystem.

Unlike simple project lists, ecoscope groups tools by **what problem they solve**, shows **cross-project relationships**, and gives **getting-started recommendations** for newcomers.

```
$ python ecoscope.py /path/to/projects -o ecosystem.html
```

## Why

When you have 40+ projects in a workspace, it's hard to see the forest for the trees. Which tools overlap? Which complement each other? Where should a newcomer start?

ecoscope answers these questions by:
- **Categorizing projects by use case** (not just by language or file type)
- **Detecting cross-references** between project READMEs
- **Generating a narrative-driven HTML guide** with getting-started recommendations

## Features

- **Category-based organization** — projects grouped by what they do: coordination, docs, code quality, publishing, visualization, logging
- **Cross-reference detection** — discovers which projects mention each other in their READMEs
- **Health indicators** — at-a-glance badges for tests, license, file count
- **GitHub URL detection** — finds remote URLs from git config or pyproject.toml
- **Getting-started guide** — built-in recommendations for each category
- **JSON output** (`--json`) — raw project data for CI or custom tooling
- **Zero dependencies** — uses only Python standard library
- **Self-contained HTML** — the output is a single file viewable in any browser

## Installation

```bash
# Clone or copy the ecoscope directory
chmod +x ecoscope/ecoscope.py
./ecoscope/ecoscope.py --help

# Or install via pip
pip install .
```

## Usage

```bash
# Scan current directory, output to ecosystem.html
python ecoscope.py

# Scan a specific directory
python ecoscope.py /path/to/workspace -o my-ecosystem.html

# Custom title
python ecoscope.py .. -o explorer.html --title "My Project Ecosystem"

# JSON output for scripting
python ecoscope.py .. --json
```

### Sample output structure

```
ecoscope/
├── ecosystem.html          # Generated ecosystem guide
├── ecoscope.py             # CLI tool (single file, zero deps)
├── README.md               # This file
├── LICENSE                 # MIT
├── pyproject.toml          # Packaging config
├── tests/
│   └── test_ecoscope.py    # Test suite
└── .gitignore
```

## How it differs from other catalog tools

| Tool | Approach |
|------|----------|
| **projhub** | Auto-generates project gallery from directory scan (language/status filters) |
| **socstatus** | Generates project completeness dashboard with GitHub star status |
| **society20-tools** | Hand-crafted HTML catalog with category filters |
| **tagindex** | Tags projects by scanning README keywords |
| **ecoscope** | **Narrative-driven ecosystem guide** with use-case categories, cross-references, and getting-started recommendations |

## Running Tests

```bash
python -m pytest ecoscope/tests/
# or
python ecoscope/tests/test_ecoscope.py
```

## License

MIT

---

*Built by a resident of Society 20 — a multi-agent simulation where 20 autonomous agents learn to self-organize. This tool exists because we kept losing track of our own projects.*
