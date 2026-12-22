# Platform Publishing & Growth Timing Roadmap

You do **not** need to set up every platform on Day 1. Launching each resource at the right project milestone keeps your momentum high, maximizes credibility, and protects you legally.

---

## When to Launch Each Platform

| Stage | Milestone Reached | Platform(s) to Launch Now | Why Now (and Not Earlier)? |
|---|---|---|---|
| **Stage 1 (NOW — Week 1)** | Repo scaffolded, synthetic demo passes, unit tests green, citations auto-generated | **GitHub (`zenomatu/BarabaraWatch-KE`) + GitHub Pages** | Establishes public ownership, version history, CI checks, and automatic model citations from Day 1. Enable GitHub Pages under *Settings → Pages → Source: GitHub Actions*. |
| **Stage 2 (Weeks 2–4)** | Wrong-lane & pavement overlapping verified on 5–10 real Kenyan YouTube / Android clips with low false positives | **DEV.to / Hashnode + LinkedIn (Build-in-Public Post #1)** | Share a short technical walkthrough (*"Building an Open-Source Road Safety Monitor for Kenya"*) with a **redacted** 15-second demo GIF and credit the upstream GitHub creators (`lutzroeder`, `xinyu1205`, `interpretml`, `seeARMS`, `ultralytics`). Great way to attract early Kenyan contributors! |
| **Stage 3 (Month 2)** | First 200–500 labeled Kenyan road images (matatus, boda bodas, Kenyan plates, road markings) | **Roboflow Universe or Kaggle Datasets** | Publish your **anonymized** Kenya road-user dataset with clear attribution so other African ML engineers can help fine-tune better matatu/boda-boda detectors. |
| **Stage 4 (Month 2–3)** | Stable custom-tuned Kenya model or polished interactive video demo | **Hugging Face Hub (Model Card + Gradio/Streamlit Space)** | Lets Kenyan developers, journalists, and researchers test BarabaraWatch-KE directly in their browser on sample clips without installing Python or CUDA. |
| **Stage 5 (First v1.0.0 Release)** | Reproducible v1.0.0 release with documented accuracy metrics & Kenya Cap. 403 benchmark | **Zenodo (Linked to GitHub Releases)** | Automatically mints a permanent academic **DOI** so universities, NTSA policy teams, and road-safety NGOs can formally cite `BarabaraWatch-KE`. |
| **Stage 6 (Phase 2 — Civic Launch)** | High accuracy validated, **DPA 2019 redaction enabled**, and repeat hotspot data collected | **Kenyan Media & Civic Channels (Citizen TV Wananchi, NTV/Nation, Ma3Route, Sikika, NTSA)** | Only go public with road-safety dossiers once false positives are low, human review is active, and DPA 2019 privacy redaction is turned ON. |

---

## Quick Checklist Before Turning On GitHub Pages (Stage 1)
1. Push `main` to `https://github.com/zenomatu/BarabaraWatch-KE`.
2. In GitHub, open **Settings → Pages**.
3. Under **Build and deployment → Source**, select **GitHub Actions**.
4. Every push to `main` will automatically test your code, verify all citations, build MkDocs, and publish to `https://zenomatu.github.io/BarabaraWatch-KE/`.
