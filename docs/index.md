# BarabaraWatch-KE

<!-- Auto-generated from models/registry.yaml and config/kenya_laws.yaml by scripts/generate_docs.py -->

![License](https://img.shields.io/badge/license-Apache--2.0-green.svg) ![Kenya](https://img.shields.io/badge/focus-Kenya%20Road%20Safety-black.svg) ![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)

> Open-source AI road safety monitoring, rolling 30-60s video/GPS evidence recording, and Kenya Traffic Act (Cap. 403) violation analysis.

## Why BarabaraWatch-KE?

Dangerous driving behaviors on Kenyan roads—wrong-way driving, matatu/car overlapping on pedestrian walkways (**Traffic Act Cap. 403, Sec. 45A**), crossing continuous yellow lines, and ignoring peak-hour lane restrictions—put commuters and pedestrians at daily risk. **BarabaraWatch-KE** is an open-source starter computer-vision & civic-tech system built to:

1. **Detect & Track Road Violations** (starting with wrong-lane, time-restricted lane, footpath overlapping, and solid-line crossing).
2. **Record 30–60s Rolling Pre-Event Clips** using a memory-safe compressed ring buffer (under ~90 MB RAM for a full 60 seconds) stamped with **EAT timestamp**, **GPS coordinates**, **Kenyan road name**, **Traffic Act Cap. 403 section**, and **SHA-256 integrity hash**.
3. **Explain Risk Transparently** using an InterpretML-ready glass-box additive risk scorer.
4. **Search Events in Plain English** (inspired by Keystone) and cluster repeat Kenyan blackspots in a persistent SQLite ledger.
5. **Prepare Privacy-Safe Public & Media Reports** (Kenya Data Protection Act 2019 blur redaction engine built in — toggled OFF during Phase 1 local testing and ready to turn ON when sharing with Kenyan media).

## Architecture Overview

```text
YouTube / Dashcam Video + Android GPS (GPX/CSV/SRT) or Static Coords
   │
   ├──► RollingClipBuffer (30-60s JPEG ring buffer, ~25-80 MB RAM)
   └──► Plug-in Detector & Tracker (YOLO11+ByteTrack or OpenCV Motion)
           │
           ▼
   WrongLaneRuleEngine (Kenya Traffic Act Cap. 403 + EAT Time Windows)
           │  [Violation Triggered]
           ├──► RAM++ Scene Tagger (optional recognize-anything adapter)
           ├──► ExplainableRiskScorer (glass-box / InterpretML EBM-ready)
           ├──► EvidencePackager (30-60s MP4 + HUD + SHA-256 + optional DPA 2019 blur)
           └──► SQLite IncidentLedger (Case IDs + Plain-English Search + 500m Hotspots)
                   │
                   ▼
           Streamlit Review Dashboard (app/dashboard.py) & Netron Inspector
```

## Quick Start (Phase 1 — Local Testing with YouTube & Android GPS)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install core package + dev tools
pip install -e ".[dev]"

# Optional: enable Ultralytics YOLO11 GPU detection & YouTube downloader
pip install -e ".[vision,youtube]"

# 3. Run the instant zero-download 36-second synthetic Kenyan road demo
barabara demo

# 4. Launch the local Streamlit review dashboard
streamlit run app/dashboard.py
```

### Testing on a YouTube Kenyan Road Video + Android GPS

```powershell
# Download a short public Kenyan road clip for local testing
python scripts/fetch_youtube_clip.py "https://www.youtube.com/watch?v=<VIDEO_ID>" --end-sec 90

# Analyze with YOLO + ByteTrack and static Nairobi coordinates (or --gpx android_track.gpx)
barabara run data/raw_videos/<clip>.mp4 --detector yolo --pre-seconds 30 \
    --road "Mombasa Road near Nyayo Stadium" --lat -1.3046 --lon 36.8245

# Export model to ONNX and inspect layers visually in Netron
barabara inspect yolo11n.pt
```

## Starter Kenya Offences Implemented (Phase 1)

| Code | Offence | Kenya Traffic Act (Cap. 403) | Typical Penalty |
|---|---|---|---|
| `WRONG_LANE_ONCOMING` | **Wrong-Lane / Oncoming Traffic Driving** | Section 52 (Disobeying signs/markings), Section 47 (Reckless Driving), Section 49 (Careless Driving) | KES 3,000-10,000 instant/minor fine; court prosecution or suspension under Sec. 47 |
| `WRONG_LANE_TIME_RESTRICTED` | **Driving in a Time-Restricted Lane (Wrong Lane at Wrong Time)** | Section 52 (Signals and signs to be obeyed) & Section 49 (Careless Driving) | KES 3,000-10,000 minor fine / court penalty |
| `PAVEMENT_OVERLAP` | **Overlapping / Driving on Pavement, Footpath, or Road Shoulder** | Section 45A(1) & (2) (Driving on pavement or pedestrian walkway) | KES 5,000 minor fine (statutory court max up to KES 30,000 or imprisonment) |
| `SOLID_LINE_CROSSING` | **Crossing Continuous Solid Yellow/White Line** | Section 52 (Road markings) & Section 47 / 49 (Reckless / Careless Driving) | KES 3,000-10,000+ / court charge if endangering oncoming traffic |

See all **14 mapped Kenyan offences & road hazards** in [docs/kenya-laws.md](docs/kenya-laws.md).

## Models, Tools & Citations

Full credit goes to the open-source authors whose models and tools power or inspire BarabaraWatch-KE (see [CITATIONS.md](CITATIONS.md), [CITATIONS.bib](CITATIONS.bib), [CITATION.cff](CITATION.cff), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)):

| Model / Tool | Creator(s) | Repository | License | Role |
|---|---|---|---|---|
| **Netron** | Lutz Roeder | [lutzroeder/netron](https://github.com/lutzroeder/netron) | `MIT` | Model Visualization & Learning |
| **Recognize Anything (RAM / RAM++)** | Xinyu Huang, Yi-Jie Huang, Youcai Zhang, Weiwei Tian, Rui Feng, Yuejie Zhang, Yanchun Xie, Yaqian Li, and Lei Zhang | [xinyu1205/recognize-anything](https://github.com/xinyu1205/recognize-anything) | `Apache-2.0` | Open-Set Scene Tagging |
| **InterpretML** | Harsha Nori, Samuel Jenkins, Paul Koch, and Rich Caruana (Microsoft InterpretML) | [interpretml/interpret](https://github.com/interpretml/interpret) | `MIT` | Explainable Risk Scoring |
| **Keystone** | Colin Armstrong | [seeARMS/keystone](https://github.com/seeARMS/keystone) | `Apache-2.0` | Local Video AI & Event Search Architecture |
| **Ultralytics YOLO (YOLOv8 / YOLO11)** | Glenn Jocher, Jing Qiu, and Ayush Chaurasia (Ultralytics) | [ultralytics/ultralytics](https://github.com/ultralytics/ultralytics) | `AGPL-3.0` | Real-Time Object Detection (Recommended Starter Backbone) |
| **ByteTrack** | Yifu Zhang, Peize Sun, Yi Jiang, Dongdong Yu, Fucheng Weng, Zehuan Yuan, Ping Luo, Wenyu Liu, and Xinggang Wang | [ifzhang/ByteTrack](https://github.com/ifzhang/ByteTrack) | `MIT` | Multi-Object Tracking (Recommended Starter Tracker) |

## Documentation Guides

- [Kenya Laws & Offence Matrix](docs/kenya-laws.md)
- [AI Models & Attribution Registry](docs/models.md)
- [Budget GPS & Android Phone Setup Guide](docs/gps-and-hardware-guide.md)
- [Platform Publishing & Growth Timing Roadmap](docs/roadmap-and-platforms.md)

## Privacy & Legal Notice

During Phase 1 local concept testing, captured clips remain **unredacted locally** (stamped `DEV: UNREDACTED (DO NOT PUBLISH)` and excluded via `.gitignore`). Before sharing any clip publicly or with Kenyan media, enable `--redact` (or click **Generate DPA 2019 Redacted Clip** in the review dashboard) to comply with Kenya's **Data Protection Act, 2019**.

## Automated Documentation

Whenever you add a new GitHub model to `models/registry.yaml` or a new Kenyan offence to `config/kenya_laws.yaml`, run:

```powershell
python scripts/generate_docs.py
```

GitHub Actions (`.github/workflows/ci-docs.yml`) automatically verifies citations and rebuilds the MkDocs site on every push to `main`.
