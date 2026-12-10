"""
Data Guard Tests

Automated checks that protect against employer data leaking into the codebase.
Run with: python3 -m unittest tests.test_data_guard -v
   or:    python3 tests/test_data_guard.py
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FORBIDDEN_NAMES = [
    r"\btql\b",
    r"total\s+quality",
    r"tql\.com",
    r"lane\s+intelligence",
    r"\btql[-_]",
    r"tql\s+backend",
]

FORBIDDEN_PATTERN = re.compile("|".join(FORBIDDEN_NAMES), re.IGNORECASE)

PROHIBITED_KEYS = [
    "customer", "shipper_name", "company_name", "contact",
    "email", "phone", "load_number", "carrier_rate", "customer_rate",
    "shipper_id", "customer_id", "contact_name", "contact_email",
    "contact_phone", "carrier_list",
]

PROHIBITED_KEY_PATTERN = re.compile(
    r"""(?:["'])(""" + "|".join(PROHIBITED_KEYS) + r""")(?:["'])""",
    re.IGNORECASE,
)

SOURCE_EXTENSIONS = {".py", ".html", ".js", ".css", ".json", ".md"}

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".env", "briefs", "data", "tests"}


def _get_source_files():
    files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            ext = os.path.splitext(f)[1].lower()
            if ext in SOURCE_EXTENSIONS:
                files.append(os.path.join(dirpath, f))
    return files


class TestDataGuard(unittest.TestCase):

    def test_no_employer_names(self):
        """No source file contains the employer's name or related terms."""
        violations = []
        for fpath in _get_source_files():
            with open(fpath, encoding="utf-8", errors="ignore") as fh:
                for lineno, line in enumerate(fh, 1):
                    if FORBIDDEN_PATTERN.search(line):
                        rel = os.path.relpath(fpath, ROOT)
                        violations.append(f"  {rel}:{lineno}: {line.strip()[:80]}")
        self.assertEqual(violations, [], "Employer name found:\n" + "\n".join(violations))

    def test_no_prohibited_data_keys(self):
        """No source file defines storage keys for customer/employer data."""
        violations = []
        for fpath in _get_source_files():
            with open(fpath, encoding="utf-8", errors="ignore") as fh:
                for lineno, line in enumerate(fh, 1):
                    match = PROHIBITED_KEY_PATTERN.search(line)
                    if match:
                        rel = os.path.relpath(fpath, ROOT)
                        violations.append(f"  {rel}:{lineno}: key '{match.group(1)}' — {line.strip()[:80]}")
        self.assertEqual(violations, [], "Prohibited data key found:\n" + "\n".join(violations))

    def test_margin_calc_no_storage(self):
        """Margin Calculator must not write to localStorage or any persistent store."""
        index_path = os.path.join(ROOT, "index.html")
        with open(index_path, encoding="utf-8") as fh:
            content = fh.read()

        mc_match = re.search(r"function\s+calcMargin\b(.*?)(?=\nfunction\s|\n// ===)", content, re.DOTALL)
        ct_match = re.search(r"function\s+calcTarget\b(.*?)(?=\nfunction\s|\n// ===)", content, re.DOTALL)

        for label, match in [("calcMargin", mc_match), ("calcTarget", ct_match)]:
            if match:
                body = match.group(1)
                self.assertNotIn("localStorage", body, f"{label}() writes to localStorage")
                self.assertNotIn("indexedDB", body, f"{label}() uses indexedDB")

    def test_claude_prompt_safe(self):
        """Outbound Claude prompts only include approved public data fields."""
        brief_path = os.path.join(ROOT, "services", "morning_brief.py")
        if not os.path.exists(brief_path):
            return

        with open(brief_path, encoding="utf-8") as fh:
            content = fh.read()

        prompt_match = re.search(r'prompt\s*=\s*f"""(.*?)"""', content, re.DOTALL)
        if not prompt_match:
            return

        prompt_text = prompt_match.group(1).lower()
        safety_line = "no employer names, customer names, or proprietary data"
        check_text = prompt_text.replace(safety_line, "")

        for forbidden in ["customer_rate", "carrier_rate", "load_number",
                          "margin_per", "shipper_name", "contact_email"]:
            self.assertNotIn(forbidden, check_text,
                             f"Claude prompt contains forbidden data field: '{forbidden}'")

    def test_no_secrets_in_source(self):
        """No hardcoded API keys or secrets in source files."""
        secret_patterns = [
            re.compile(r'(?:api_key|apikey|secret|token|password)\s*=\s*["\'][^"\']{8,}["\']', re.IGNORECASE),
            re.compile(r'sk-[a-zA-Z0-9]{20,}'),
        ]
        violations = []
        for fpath in _get_source_files():
            if fpath.endswith(".md"):
                continue
            with open(fpath, encoding="utf-8", errors="ignore") as fh:
                for lineno, line in enumerate(fh, 1):
                    if "environ" in line or "getenv" in line or "example" in line.lower():
                        continue
                    for pat in secret_patterns:
                        if pat.search(line):
                            rel = os.path.relpath(fpath, ROOT)
                            violations.append(f"  {rel}:{lineno}: {line.strip()[:80]}")
        self.assertEqual(violations, [], "Possible secret in source:\n" + "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
