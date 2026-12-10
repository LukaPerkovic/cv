# Luka Perkovic – CV

[![Build](https://github.com/<your-github-handle>/cv/actions/workflows/build.yml/badge.svg)](https://github.com/<your-github-handle>/cv/actions/workflows/build.yml)

**📄 [Download latest PDF](https://github.com/<your-github-handle>/cv/releases/download/latest/Luka_Perkovic_CV.pdf)**

Senior Machine Learning Engineer based in Málaga, Spain. This repo is my CV, maintained as code.

## Why a CV in a repo?

Because I treat documents the way I treat software: version-controlled, reviewed by CI, reproducible, and never containing secrets.

## Pipeline

```mermaid
flowchart LR
    A[cv.yaml] --> B[Gitleaks<br/>full-history PII scan]
    B --> C[RenderCV<br/>YAML → Typst → PDF]
    C --> D[PII check<br/>on rendered text]
    D --> E[ATS check<br/>text-layer parsing]
    E --> F[Release<br/>latest PDF]
```

| Stage | What it does |
|---|---|
| **PII scan** | Gitleaks with custom rules scans the entire git history, so personal data can't slip in even once |
| **Render** | [RenderCV](https://github.com/rendercv/rendercv) turns structured YAML into a typeset PDF |
| **PII check** | Extracts text from the *output* PDF and fails on phone numbers or emails |
| **ATS check** | Verifies what applicant tracking systems see: name at top, standard sections, reading order, no icon garbage |
| **Release** | Publishes the PDF to a stable download link |

## Privacy model

- This public version contains **no personal contact data**. Phone, email and photo are *available upon request* or via LinkedIn.
- The full version is built in a separate **private** repository that merges private fields in at build time. Personal data never touches this repo or its history.

## Edit & build

- **From any browser:** press `.` in this repo to open github.dev, edit `cv.yaml`, and commit. CI does the rest.
- **Locally:**
  ```bash
  pip install "rendercv[full]"
  VARIANT=ai-systems bash scripts/select-variant.sh cv.yaml > rendered.yaml
  rendercv render rendered.yaml
  ```

The CV source supports role-specific variants: shared content is written once, and variant-specific bullets are tagged.
  
