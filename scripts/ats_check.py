#!/usr/bin/env python3
"""ATS sanity checks on the PDF text layer (what a parser actually sees)."""
import os
import subprocess
import sys

pdf = sys.argv[1]
name = sys.argv[2] if len(sys.argv) > 2 else None
text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True, check=True).stdout
low = text.lower()
errors, warnings = [], []

if name and name.lower() not in low[:300]:
    errors.append("Name not at the top of the text layer")

headings = ["experience", "education", "skills"]
positions = [low.find(h) for h in headings]
if -1 in positions:
    missing = [h for h, p in zip(headings, positions) if p == -1]
    errors.append(f"Missing standard section(s): {', '.join(missing)}")
elif positions != sorted(positions):
    warnings.append("Sections extract in unusual order (multi-column layout?)")

if len(text.split()) < 150:
    errors.append("Very little extractable text, possibly rendered as images")

icons = {c for c in text if 0xE000 <= ord(c) <= 0xF8FF}
if icons:
    warnings.append(f"{len(icons)} icon glyph(s) in text layer; ATS may show garbage. Consider disabling header icons.")

if any(lig in text for lig in ("\ufb00", "\ufb01", "\ufb02", "\ufb03", "\ufb04")):
    warnings.append("Ligatures in text layer (e.g. 'fi'); some parsers mangle these")

report = ["## ATS check"]
report += [f"- ❌ {e}" for e in errors] + [f"- ⚠️ {w}" for w in warnings]
if not errors and not warnings:
    report.append("- ✅ All checks passed")
print("\n".join(report))
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
        f.write("\n".join(report) + "\n")
sys.exit(1 if errors else 0)
