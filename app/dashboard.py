"""Local Streamlit Review & Concept Testing Dashboard for BarabaraWatch-KE.

Launch with:
    streamlit run app/dashboard.py
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from barabarawatch.evidence.redactor import PrivacyRedactor, RedactionConfig
from barabarawatch.storage.ledger import IncidentLedger

st.set_page_config(
    page_title="BarabaraWatch-KE Review Dashboard",
    page_icon="🚦",
    layout="wide",
)

st.title("🚦 BarabaraWatch-KE — Road Safety Evidence & Review Dashboard")
st.caption(
    "Phase 1 Concept Testing Mode: Clips are unredacted locally for validation. "
    "Use the DPA 2019 Redaction button before sharing any clip publicly or with Kenyan media."
)

db_path = st.sidebar.text_input("Ledger SQLite Path", value="data/barabarawatch.db")
ledger = IncidentLedger(db_path)

query = st.sidebar.text_input(
    "Plain-English Search (Keystone-style)",
    placeholder="e.g. wrong_lane Mombasa bus",
)
status_filter = st.sidebar.selectbox(
    "Filter by Status",
    ["ALL", "PENDING_REVIEW", "VERIFIED", "REJECTED", "REPORTED", "ESCALATED"],
)

incidents = (
    ledger.search_plain_english(query)
    if query.strip()
    else ledger.list_incidents(status=None if status_filter == "ALL" else status_filter)
)
if query.strip() and status_filter != "ALL":
    incidents = [i for i in incidents if i.status == status_filter]

# Top metrics strip
hotspots = ledger.get_hotspots()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Logged Incidents", len(incidents))
c2.metric("Verified", sum(1 for i in incidents if i.status == "VERIFIED"))
c3.metric("High / Critical Risk", sum(1 for i in incidents if i.risk_level in {"HIGH", "CRITICAL"}))
c4.metric("Active Hotspots (500m)", len(hotspots))

tab_review, tab_hotspots = st.tabs(["Incident Review Queue", "Kenya Hotspot Clusters"])

with tab_review:
    if not incidents:
        st.info(
            "No incidents logged yet. Run `barabara demo` in your terminal to test the full "
            "30-second ring buffer + wrong-lane detection pipeline!"
        )
    else:
        selected_id = st.selectbox(
            "Select Case ID to Inspect",
            options=[i.case_id for i in incidents],
            format_func=lambda cid: next(
                f"{i.case_id} | {i.offence_code} | {i.risk_level} ({i.risk_score:.0f}) | {i.status}"
                for i in incidents
                if i.case_id == cid
            ),
        )
        rec = next(i for i in incidents if i.case_id == selected_id)

        left, right = st.columns([1.2, 1.0])
        with left:
            st.subheader(f"{rec.case_id} — {rec.offence_name}")
            st.markdown(f"**Statute:** {rec.statute_sections}")
            st.markdown(
                f"**Location:** {rec.road_name} ({rec.county}) — "
                f"`{rec.latitude:.5f}, {rec.longitude:.5f}`"
            )
            st.markdown(f"**Timestamp (EAT):** `{rec.event_time_eat}`")
            st.markdown(f"**Summary:** {rec.description}")
            st.markdown(f"**RAM++ / Scene Tags:** `{', '.join(rec.scene_tags)}`")
            st.code(f"SHA-256: {rec.clip_sha256 or 'pending'}", language="text")

            kf = Path(rec.keyframe_path)
            if kf.exists():
                st.image(str(kf), caption="Captured Violation Keyframe", use_container_width=True)

            clip = Path(rec.clip_path)
            if clip.exists():
                st.video(str(clip))

            if rec.redacted_clip_path and Path(rec.redacted_clip_path).exists():
                st.success(f"DPA 2019 Redacted Clip Ready: `{rec.redacted_clip_path}`")
                st.video(rec.redacted_clip_path)

        with right:
            st.subheader("Explainable Risk Score (InterpretML-Ready)")
            st.metric(
                "Risk Score",
                f"{rec.risk_score:.1f} / 100",
                delta=rec.risk_level,
            )
            st.caption(rec.risk_explanation.get("summary", ""))
            contribs = rec.risk_explanation.get("contributions", {})
            if contribs:
                st.bar_chart(contribs)

            st.divider()
            st.subheader("Human Review Decision")
            notes = st.text_area("Reviewer Notes", value=rec.reviewer_notes)
            b1, b2, b3 = st.columns(3)
            if b1.button("✅ Verify", use_container_width=True):
                ledger.update_status(rec.case_id, "VERIFIED", notes)
                st.success("Marked VERIFIED.")
                st.rerun()
            if b2.button("❌ Reject False Positive", use_container_width=True):
                ledger.update_status(rec.case_id, "REJECTED", notes)
                st.warning("Marked REJECTED.")
                st.rerun()
            if b3.button("🛡️ Generate DPA 2019 Redacted Clip", use_container_width=True):
                clip_p = Path(rec.clip_path)
                if clip_p.exists():
                    out_red = clip_p.with_name(f"{rec.case_id}_redacted.mp4")
                    redactor = PrivacyRedactor(RedactionConfig(enabled=True))
                    redactor.redact_video_file(clip_p, out_red)
                    ledger.update_artifact_hashes(rec.case_id, rec.clip_sha256, str(out_red))
                    st.success(f"Created redacted copy: {out_red}")
                    st.rerun()

with tab_hotspots:
    if not hotspots:
        st.info("Hotspot clusters appear automatically once incidents are logged.")
    else:
        st.dataframe(
            [
                {
                    "Cluster": h.cluster_id,
                    "Tier": h.escalation_tier,
                    "Road": h.road_name,
                    "County": h.county,
                    "Incidents": h.incident_count,
                    "Top Offence": h.top_offence,
                    "Avg Risk": h.avg_risk_score,
                    "Lat": h.center_lat,
                    "Lon": h.center_lon,
                }
                for h in hotspots
            ],
            use_container_width=True,
        )
