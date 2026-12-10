#!/usr/bin/env python3
"""
Tailor a RenderCV YAML to a job description using GitHub Models (free tier).

Guardrails (enforced in code, not just the prompt):
  - The model can only reorder/select existing bullets and skills.
  - Summary and rewrites are rejected if they introduce numbers or tech terms
    not already present in the CV.
  - Runs on the PUBLIC cv.yaml, so PII never reaches the model.
  - On any LLM failure, the original CV is used unchanged.

Usage: JOB_DESCRIPTION="..." GITHUB_TOKEN=... python tailor.py cv.yaml tailored.yaml
"""
import json
import os
import re
import sys
import urllib.request

import yaml

API = "https://models.github.ai/inference/chat/completions"
MODEL = os.environ.get("MODEL", "openai/gpt-4.1-mini")
ALLOW_REWRITE = os.environ.get("ALLOW_REWRITE", "false") == "true"
MIN_BULLETS = 2

SYSTEM = """You tailor a CV to a job description. Strict rules:
- Never invent experience, tools, metrics, employers, or titles.
- You may only: reorder bullets, drop irrelevant bullets, reorder skills,
  write a 2-3 sentence professional summary using ONLY facts in the CV,
  and (only if rewrites_allowed) rephrase bullets to mirror the job's terminology
  without adding facts.
- Do not state years of experience or any number not present in the CV.
Respond with JSON only:
{"summary": str,
 "experience": [{"i": int, "order": [int], "rewrites": {"<bullet index>": str}}],
 "skills": [{"label": str, "items": [str]}],
 "matched_keywords": [str],
 "missing_keywords": [str]}"""


def nums(s: str) -> set:
    return set(re.findall(r"\d+(?:[.,]\d+)?", s))


def tech(s: str) -> set:
    """Tech-looking tokens: AWS, PyTorch, LangGraph, S3, GPT4..."""
    pattern = r"\b(?:[A-Z]{2,}[A-Za-z0-9]*|[A-Za-z]+[A-Z][A-Za-z0-9]*|[A-Za-z]*\d[A-Za-z0-9]*)\b"
    return {t.lower() for t in re.findall(pattern, s)}


def call_llm(user_prompt: str) -> dict:
    body = {
        "model": MODEL,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": user_prompt}],
    }
    req = urllib.request.Request(
        API,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        content = json.load(r)["choices"][0]["message"]["content"]
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
    return json.loads(content)


def dump(data, path):
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


def report(lines):
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main(src, dst):
    with open(src, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    jd = os.environ.get("JOB_DESCRIPTION", "").strip()
    if not jd:
        dump(data, dst)
        return

    secs = data["cv"]["sections"]
    corpus = yaml.safe_dump(data, allow_unicode=True)
    corpus_nums, corpus_tech = nums(corpus), tech(corpus)

    view = {
        "rewrites_allowed": ALLOW_REWRITE,
        "experience": [
            {"i": i, "company": e["company"], "position": e["position"],
             "bullets": {str(j): b for j, b in enumerate(e.get("highlights", []))}}
            for i, e in enumerate(secs.get("experience", []))
        ],
        "skills": [
            {"label": s["label"], "items": [x.strip() for x in s["details"].split(",")]}
            for s in secs.get("skills", [])
        ],
    }

    try:
        out = call_llm(f"JOB DESCRIPTION:\n{jd}\n\nCV:\n{json.dumps(view, ensure_ascii=False)}")
    except Exception as e:  # never block an export because the LLM is down
        report(["## Tailoring", f"- ⚠️ LLM call failed ({e}); using untailored CV"])
        dump(data, dst)
        return

    log = ["## Tailoring", f"Model: `{MODEL}` · rewrites: {ALLOW_REWRITE}"]

    # Experience: reorder / select / optionally rephrase
    for item in out.get("experience", []):
        i = item.get("i")
        if not isinstance(i, int) or not 0 <= i < len(secs["experience"]):
            continue
        entry = secs["experience"][i]
        orig = entry.get("highlights", [])
        order = list(dict.fromkeys(o for o in item.get("order", [])
                                   if isinstance(o, int) and 0 <= o < len(orig)))
        if len(order) < min(MIN_BULLETS, len(orig)):
            order = list(range(len(orig)))
        rewrites = item.get("rewrites") or {}
        new = []
        for o in order:
            bullet = orig[o]
            rw = rewrites.get(str(o))
            if ALLOW_REWRITE and rw:
                if nums(rw) <= nums(bullet) and tech(rw) <= corpus_tech:
                    bullet = rw
                else:
                    log.append(f"- ❌ Rejected rewrite (new facts): _{rw}_")
            new.append(bullet)
        entry["highlights"] = new
        log.append(f"- {entry['company']}: kept {len(order)}/{len(orig)} bullets, order {order}")

    # Skills: reorder labels and items, never drop
    out_skills = {s.get("label"): s.get("items", []) for s in out.get("skills", [])}
    label_rank = {label: n for n, label in enumerate(out_skills)}
    for s in secs.get("skills", []):
        orig = [x.strip() for x in s["details"].split(",")]
        picked = list(dict.fromkeys(x for x in out_skills.get(s["label"], []) if x in orig))
        s["details"] = ", ".join(picked + [x for x in orig if x not in picked])
    if "skills" in secs:
        secs["skills"].sort(key=lambda s: label_rank.get(s["label"], 99))

    # Summary: only if it contains no new facts
    summary = (out.get("summary") or "").strip()
    if summary and nums(summary) <= corpus_nums and tech(summary) <= corpus_tech:
        data["cv"]["sections"] = {"summary": [summary], **secs}
        log.append(f"- Summary: _{summary}_")
    elif summary:
        log.append(f"- ❌ Rejected summary (new facts): _{summary}_")

    log.append(f"- ✅ Matched keywords: {', '.join(out.get('matched_keywords', [])) or '-'}")
    log.append(f"- 🔍 Missing keywords (add to cv.yaml only if true): "
               f"{', '.join(out.get('missing_keywords', [])) or '-'}")
    report(log)
    dump(data, dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
