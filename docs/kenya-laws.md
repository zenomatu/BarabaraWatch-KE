# Kenya Road Offences & Traffic Act (Cap. 403) Catalog

<!-- Auto-generated from config/kenya_laws.yaml by scripts/generate_docs.py -->

**Jurisdiction:** Republic of Kenya  
**Primary Statute:** Traffic Act (Cap. 403), Laws of Kenya  
**Timezone:** `Africa/Nairobi` (EAT, UTC+3)

> **Disclaimer:** Legal section mappings are provided as structured civic-tech reference metadata for reviewers and researchers, not formal legal advice.

| Code | Offence | Statute & Sections | Typical Penalty | Pre-Clip | Target Phase |
|---|---|---|---|---|---|
| `WRONG_LANE_ONCOMING` | **Wrong-Lane / Oncoming Traffic Driving** | Traffic Act (Cap. 403): Section 52 (Disobeying signs/markings), Section 47 (Reckless Driving), Section 49 (Careless Driving) | KES 3,000-10,000 instant/minor fine; court prosecution or suspension under Sec. 47 | 30s | Phase 1 (MVP) |
| `WRONG_LANE_TIME_RESTRICTED` | **Driving in a Time-Restricted Lane (Wrong Lane at Wrong Time)** | Traffic Act (Cap. 403): Section 52 (Signals and signs to be obeyed) & Section 49 (Careless Driving) | KES 3,000-10,000 minor fine / court penalty | 30s | Phase 1 (MVP) |
| `PAVEMENT_OVERLAP` | **Overlapping / Driving on Pavement, Footpath, or Road Shoulder** | Traffic Act (Cap. 403): Section 45A(1) & (2) (Driving on pavement or pedestrian walkway) | KES 5,000 minor fine (statutory court max up to KES 30,000 or imprisonment) | 30s | Phase 1 (MVP) |
| `SOLID_LINE_CROSSING` | **Crossing Continuous Solid Yellow/White Line** | Traffic Act (Cap. 403): Section 52 (Road markings) & Section 47 / 49 (Reckless / Careless Driving) | KES 3,000-10,000+ / court charge if endangering oncoming traffic | 45s | Phase 1-2 |
| `RED_LIGHT_VIOLATION` | **Jumping Red Traffic Lights / Blocking Yellow Box** | Traffic Act (Cap. 403): Section 52 (Signals and signs to be obeyed) & Section 53 (Obstruction) | KES 3,000-10,000 minor fine + demerit points | 30s | Phase 2 |
| `BODA_EXCESS_PILLION` | **Motorcycle (Boda Boda) Excess Pillion ('Mishikaki')** | Traffic Act (Cap. 403): Section 60 (Restriction on pillion riding) | KES 1,000 minor fine | 30s | Phase 2 |
| `BODA_NO_SAFETY_GEAR` | **Motorcycle Missing Helmet or Reflector Jacket** | Traffic Act (Cap. 403): Section 103B (Helmets and reflector jackets) & NTSA Motorcycle Regulations | Statutory fine / vehicle impoundment | 30s | Phase 2 |
| `PSV_UNDESIGNATED_STAGE` | **PSV Picking/Dropping Passengers at Undesignated Stage & Obstruction** | Traffic Act (Cap. 403): Section 53 (Obstruction) & PSV Licensing / Traffic Rules | KES 3,000 (driver undesignated stop) / up to KES 10,000 (obstruction) | 60s | Phase 2 |
| `ZEBRA_CROSSING_FAIL_YIELD` | **Failure to Yield at Zebra Crossing** | Traffic Act (Cap. 403): Section 49 (Careless Driving) & Traffic Signs Rules (Pedestrian Crossings) | Careless driving fine / mandatory court appearance | 30s | Phase 2 |
| `MISSING_OBSCURED_PLATES` | **Missing, Defaced, or Obscured Identification Plates** | Traffic Act (Cap. 403): Sections 12(1) & 14 (Traffic Rules r. 7) | KES 10,000 minor fine | 30s | Phase 2 |
| `EXCESSIVE_SPEED` | **Exceeding Statutory Speed Limit** | Traffic Act (Cap. 403): Sections 42 & 43; Traffic (Minor Offences) Rules Schedule | 6-10 km/h: KES 500; 11-15: KES 3,000; 16-20: KES 10,000; >20: Court | 30s | Phase 3 |
| `DEFECTIVE_OR_SMOKE_EMISSIONS` | **Defective Lights / Unroadworthy Vehicle / Excessive Black Smoke** | Traffic Act (Cap. 403): Section 55 (Condition of vehicles), Sections 56 & 58, EMCA Air Quality Regulations | KES 10,000-50,000 / defect rectification notice | 30s | Phase 3 |
| `PSV_OVERLOADING_HANGING` | **PSV Overloading / Hanging Passengers ('Dandia') & Unsafe Cargo** | Traffic Act (Cap. 403): Section 100 (PSV passenger capacity) & Section 56 (Limitation of loads) | Up to KES 50,000+ / PSV license suspension | 30s | Phase 3 |
| `ROAD_INFRASTRUCTURE_HAZARD` | **Road Infrastructure Hazard (Potholes, Broken Signals, Missing Manhole)** | Kenya Roads Act (Authority Duty of Care): KeNHA / KURA / KeRRA Road Maintenance Mandate | Civic maintenance escalation (non-punitive) | 30s | Phase 2-3 |

## Detection Notes by Offence

### `WRONG_LANE_ONCOMING` — Wrong-Lane / Oncoming Traffic Driving
- **Kenyan Road Context:** Vehicle travelling opposite to legal lane flow to bypass congestion or take illegal shortcuts.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 52 (Disobeying signs/markings), Section 47 (Reckless Driving), Section 49 (Careless Driving)
- **AI / Visual Method:** Multi-object tracking heading vector vs. lane flow vector + sustained frame count

### `WRONG_LANE_TIME_RESTRICTED` — Driving in a Time-Restricted Lane (Wrong Lane at Wrong Time)
- **Kenyan Road Context:** Vehicle using a peak-hour reversible lane, emergency/BRT corridor, or time-restricted lane outside permitted hours.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 52 (Signals and signs to be obeyed) & Section 49 (Careless Driving)
- **AI / Visual Method:** Lane ROI polygon occupancy evaluated against Africa/Nairobi (EAT) active schedule windows

### `PAVEMENT_OVERLAP` — Overlapping / Driving on Pavement, Footpath, or Road Shoulder
- **Kenyan Road Context:** Matatus, boda bodas, or private cars mounting pedestrian footpaths or road shoulders to beat Nairobi/urban traffic jams.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 45A(1) & (2) (Driving on pavement or pedestrian walkway)
- **AI / Visual Method:** Footpath/shoulder ROI polygon intrusion with minimum dwell duration

### `SOLID_LINE_CROSSING` — Crossing Continuous Solid Yellow/White Line
- **Kenyan Road Context:** Illegal overtaking across solid centerlines on blind hills, bends, or highways (e.g., Nairobi-Nakuru, Mombasa Rd).
- **Law Referenced:** Traffic Act (Cap. 403) — Section 52 (Road markings) & Section 47 / 49 (Reckless / Careless Driving)
- **AI / Visual Method:** Virtual solid-line divider crossing detection between consecutive track centroids

### `RED_LIGHT_VIOLATION` — Jumping Red Traffic Lights / Blocking Yellow Box
- **Kenyan Road Context:** Failing to stop at red traffic signals or obstructing intersections during peak hours.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 52 (Signals and signs to be obeyed) & Section 53 (Obstruction)
- **AI / Visual Method:** Traffic-light state classifier + stop-line crossing check

### `BODA_EXCESS_PILLION` — Motorcycle (Boda Boda) Excess Pillion ('Mishikaki')
- **Kenyan Road Context:** Carrying more than one passenger in addition to the rider on a two-wheeled motorcycle.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 60 (Restriction on pillion riding)
- **AI / Visual Method:** Motorcycle box overlap counting >2 detected persons

### `BODA_NO_SAFETY_GEAR` — Motorcycle Missing Helmet or Reflector Jacket
- **Kenyan Road Context:** Boda boda rider or passenger operating without a fastened helmet or reflective jacket.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 103B (Helmets and reflector jackets) & NTSA Motorcycle Regulations
- **AI / Visual Method:** Head/torso secondary classifier on tracked motorcycles

### `PSV_UNDESIGNATED_STAGE` — PSV Picking/Dropping Passengers at Undesignated Stage & Obstruction
- **Kenyan Road Context:** Matatus or buses stopping mid-lane or at unauthorized locations, causing severe traffic obstruction.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 53 (Obstruction) & PSV Licensing / Traffic Rules
- **AI / Visual Method:** Bus/van stationary dwell outside geofenced bus stages + nearby boarding pedestrians

### `ZEBRA_CROSSING_FAIL_YIELD` — Failure to Yield at Zebra Crossing
- **Kenyan Road Context:** Encroaching on a marked pedestrian crossing or overtaking a vehicle stopped for pedestrians.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 49 (Careless Driving) & Traffic Signs Rules (Pedestrian Crossings)
- **AI / Visual Method:** Co-presence of crossing pedestrian + non-decelerating vehicle entering crosswalk ROI

### `MISSING_OBSCURED_PLATES` — Missing, Defaced, or Obscured Identification Plates
- **Kenyan Road Context:** Vehicles operating without properly affixed, legible front/rear Kenyan registration plates.
- **Law Referenced:** Traffic Act (Cap. 403) — Sections 12(1) & 14 (Traffic Rules r. 7)
- **AI / Visual Method:** Plate detector null/occluded check on clear rear/front vehicle crop

### `EXCESSIVE_SPEED` — Exceeding Statutory Speed Limit
- **Kenyan Road Context:** Speeding beyond 50 km/h urban limits, school zones, or highway limits (80 km/h PSV / 100-110 km/h private).
- **Law Referenced:** Traffic Act (Cap. 403) — Sections 42 & 43; Traffic (Minor Offences) Rules Schedule
- **AI / Visual Method:** Perspective homography speed estimation or calibrated GPS/optical flow

### `DEFECTIVE_OR_SMOKE_EMISSIONS` — Defective Lights / Unroadworthy Vehicle / Excessive Black Smoke
- **Kenyan Road Context:** Night driving without headlights/taillights or heavy diesel exhaust plumes obscuring visibility.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 55 (Condition of vehicles), Sections 56 & 58, EMCA Air Quality Regulations
- **AI / Visual Method:** Night headlamp luminance check & exhaust smoke classifier / RAM++ scene tags

### `PSV_OVERLOADING_HANGING` — PSV Overloading / Hanging Passengers ('Dandia') & Unsafe Cargo
- **Kenyan Road Context:** Passengers or touts hanging from open matatu doors or dangerously stacked commercial loads.
- **Law Referenced:** Traffic Act (Cap. 403) — Section 100 (PSV passenger capacity) & Section 56 (Limitation of loads)
- **AI / Visual Method:** Person-at-vehicle-door-edge proximity detection on moving PSVs

### `ROAD_INFRASTRUCTURE_HAZARD` — Road Infrastructure Hazard (Potholes, Broken Signals, Missing Manhole)
- **Kenyan Road Context:** Non-driver road hazards reportable to KeNHA, KURA, KeRRA, or County Governments to improve road safety holistically.
- **Law Referenced:** Kenya Roads Act (Authority Duty of Care) — KeNHA / KURA / KeRRA Road Maintenance Mandate
- **AI / Visual Method:** Hazard detector / RAM++ tagging + GPS geotagging
