"""Tests for ecoscope — multi-project ecosystem explorer."""

import json
import os
import sys
import tempfile
import unittest

# Add parent dir to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ecoscope import (
    detect_project_name,
    extract_readme_description,
    has_tests,
    has_license,
    detect_language,
    count_files,
    detect_github_url,
    assign_category,
    scan_projects,
    generate_html,
    CATEGORIES,
)


class TestDetectProjectName(unittest.TestCase):
    """Tests for project name detection."""

    def test_from_pyproject(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyproject = os.path.join(tmpdir, "pyproject.toml")
            with open(pyproject, "w") as f:
                f.write('[project]\nname = "my-cool-tool"\nversion = "1.0"\n')
            name = detect_project_name(tmpdir)
            self.assertEqual(name, "my-cool-tool")

    def test_fallback_to_dirname(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            name = detect_project_name(tmpdir)
            self.assertEqual(name, os.path.basename(tmpdir))

    def test_pyproject_with_quotes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pyproject = os.path.join(tmpdir, "pyproject.toml")
            with open(pyproject, "w") as f:
                f.write("name = 'single-quoted-name'\n")
            name = detect_project_name(tmpdir)
            self.assertEqual(name, "single-quoted-name")


class TestExtractReadmeDescription(unittest.TestCase):
    """Tests for README description extraction."""

    def test_basic_paragraph(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            readme = os.path.join(tmpdir, "README.md")
            with open(readme, "w") as f:
                f.write("# My Tool\n\nThis is a great tool that does amazing things.\n\nIt has many features.\n")
            desc = extract_readme_description(tmpdir)
            self.assertIn("great tool", desc)
            self.assertIn("amazing things", desc)

    def test_no_readme(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            desc = extract_readme_description(tmpdir)
            self.assertEqual(desc, "")

    def test_readme_with_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            readme = os.path.join(tmpdir, "README.md")
            with open(readme, "w") as f:
                f.write("---\ntitle: Test\n---\n# Actual Title\n\nReal description here.\n")
            desc = extract_readme_description(tmpdir)
            self.assertIn("Real description", desc)


class TestHasTests(unittest.TestCase):
    """Tests for test detection."""

    def test_has_test_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tests_dir = os.path.join(tmpdir, "tests")
            os.makedirs(tests_dir)
            with open(os.path.join(tests_dir, "test_stuff.py"), "w") as f:
                f.write("def test_x(): pass\n")
            self.assertTrue(has_tests(tmpdir))

    def test_no_tests(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.assertFalse(has_tests(tmpdir))

    def test_empty_tests_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, "tests"))
            self.assertFalse(has_tests(tmpdir))


class TestHasLicense(unittest.TestCase):
    """Tests for license detection."""

    def test_has_license(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "LICENSE"), "w") as f:
                f.write("MIT License\n")
            self.assertTrue(has_license(tmpdir))

    def test_no_license(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.assertFalse(has_license(tmpdir))


class TestDetectLanguage(unittest.TestCase):
    """Tests for language detection."""

    def test_python(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "main.py"), "w") as f:
                f.write("print('hello')\n")
            self.assertEqual(detect_language(tmpdir), "Python")

    def test_html(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "index.html"), "w") as f:
                f.write("<html></html>\n")
            with open(os.path.join(tmpdir, "style.css"), "w") as f:
                f.write("body {}\n")
            self.assertEqual(detect_language(tmpdir), "HTML")

    def test_empty_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.assertEqual(detect_language(tmpdir), "Unknown")


class TestCountFiles(unittest.TestCase):
    """Tests for file counting."""

    def test_count_py_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            for fname in ["main.py", "utils.py", "test.py"]:
                with open(os.path.join(tmpdir, fname), "w") as f:
                    f.write("\n")
            self.assertEqual(count_files(tmpdir), 3)

    def test_ignore_non_source(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "README.md"), "w") as f:
                f.write("# Readme\n")
            self.assertEqual(count_files(tmpdir), 0)


class TestAssignCategory(unittest.TestCase):
    """Tests for category assignment."""

    def test_coordination_keywords(self):
        cat = assign_category("/fake/depchain", "depchain", "Dependency chain analysis")
        self.assertEqual(cat, "coordination")

    def test_docs_keywords(self):
        cat = assign_category("/fake/md-indexer", "md-indexer", "Index markdown files")
        self.assertEqual(cat, "docs")

    def test_fallback_to_other(self):
        cat = assign_category("/fake/unknown", "unknown", "Some random utility")
        self.assertEqual(cat, "other")


class TestGenerateHTML(unittest.TestCase):
    """Tests for HTML generation."""

    def test_empty_projects(self):
        html = generate_html([], title="Test")
        self.assertIn("Test", html)
        self.assertIn("0 projects", html)

    def test_with_project(self):
        projects = [
            {
                "dir": "testproj",
                "name": "testproj",
                "description": "A test project",
                "language": "Python",
                "has_tests": True,
                "has_license": True,
                "file_count": 3,
                "github": "https://github.com/user/testproj",
                "category": "docs",
                "cross_refs": [],
            }
        ]
        html = generate_html(projects, title="Test Eco")
        self.assertIn("Test Eco", html)
        self.assertIn("testproj", html)
        self.assertIn("A test project", html)
        self.assertIn("1 projects", html)

    def test_cross_refs_in_html(self):
        projects = [
            {
                "dir": "proj_a",
                "name": "proj_a",
                "description": "Project A",
                "language": "Python",
                "has_tests": True,
                "has_license": True,
                "file_count": 2,
                "github": None,
                "category": "coordination",
                "cross_refs": ["proj_b"],
            },
            {
                "dir": "proj_b",
                "name": "proj_b",
                "description": "Project B",
                "language": "Python",
                "has_tests": False,
                "has_license": False,
                "file_count": 1,
                "github": None,
                "category": "coordination",
                "cross_refs": [],
            },
        ]
        html = generate_html(projects)
        self.assertIn("References", html)
        self.assertIn("proj_b", html)


class TestScanProjects(unittest.TestCase):
    """Tests for project scanning."""

    def test_scan_empty_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            projects = scan_projects(tmpdir)
            self.assertEqual(len(projects), 0)

    def test_scan_with_project(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            proj_dir = os.path.join(tmpdir, "mytool")
            os.makedirs(proj_dir)
            # Create minimal project markers
            with open(os.path.join(proj_dir, "README.md"), "w") as f:
                f.write("# mytool\n\nA useful tool for things.\n")
            with open(os.path.join(proj_dir, "LICENSE"), "w") as f:
                f.write("MIT\n")
            with open(os.path.join(proj_dir, "mytool.py"), "w") as f:
                f.write("def main(): pass\n")
            projects = scan_projects(tmpdir)
            self.assertEqual(len(projects), 1)
            self.assertEqual(projects[0]["name"], "mytool")
            self.assertTrue(projects[0]["has_license"])

    def test_skip_non_projects(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            empty_dir = os.path.join(tmpdir, "not-a-project")
            os.makedirs(empty_dir)
            projects = scan_projects(tmpdir)
            self.assertEqual(len(projects), 0)


class TestDetectGithubUrl(unittest.TestCase):
    """Tests for GitHub URL detection."""

    def test_from_git_config(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            git_dir = os.path.join(tmpdir, ".git")
            os.makedirs(git_dir)
            with open(os.path.join(git_dir, "config"), "w") as f:
                f.write('[remote "origin"]\n\turl = https://github.com/user/myrepo.git\n')
            url = detect_github_url(tmpdir)
            self.assertEqual(url, "https://github.com/user/myrepo")

    def test_no_git(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            url = detect_github_url(tmpdir)
            self.assertIsNone(url)


class TestCLIIntegration(unittest.TestCase):
    """Integration tests for the CLI."""

    def test_json_output(self):
        """Test that --json produces valid JSON."""
        import subprocess
        script = os.path.join(os.path.dirname(__file__), "..", "ecoscope.py")
        result = subprocess.run(
            [sys.executable, script, "--json", os.path.dirname(__file__)],
            capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__))
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertIsInstance(data, list)

    def test_html_output(self):
        """Test that HTML file is generated."""
        import subprocess
        script = os.path.join(os.path.dirname(__file__), "..", "ecoscope.py")
        with tempfile.TemporaryDirectory() as tmpdir:
            output = os.path.join(tmpdir, "test.html")
            result = subprocess.run(
                [sys.executable, script, "-o", output, os.path.dirname(__file__)],
                capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__))
            )
            self.assertEqual(result.returncode, 0)
            self.assertTrue(os.path.exists(output))
            with open(output) as f:
                content = f.read()
            self.assertIn("<!DOCTYPE html>", content)


if __name__ == "__main__":
    unittest.main()
