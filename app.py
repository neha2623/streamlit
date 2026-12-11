
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from analysis.pipeline import run_analysis, run_comparison
from quartus.experiment_manager import run_existing_project
from quartus.report_extractor import compare_metrics


ROOT = Path(__file__).resolve().parent

BASELINE_DIR = ROOT / "PATHPILOT" / "Quartus_Project" / "baseline"
CANDIDATE_DIR = ROOT / "PATHPILOT" / "Quartus_Project" / "optimized"

BASELINE_REPORTS = ROOT / "PATHPILOT" / "Reports" / "baseline"
CANDIDATE_REPORTS = ROOT / "PATHPILOT" / "Reports" / "optimized"

COMPARISON_FILE = ROOT / "outputs" / "baseline_vs_candidate.json"


st.set_page_config(
    page_title="PathPilot",
    page_icon="🧭",
    layout="wide"
)


def save_upload(uploaded_file: object, destination: Path) -> Path:
    """Save a Streamlit upload to a temporary file."""
    destination.write_bytes(uploaded_file.getvalue())
    return destination


def show_analysis_results(results: dict) -> None:
    """Display the output of the existing timing analysis pipeline."""

    summary = results["summary"]
    critical = summary.get("critical_path")

    st.subheader("Timing Summary")

    col1, col2, col3 = st.columns(3)

    col1.metric("Total paths", summary["total_paths"])
    col2.metric("Violating paths", summary["violating_paths"])

    slack = summary.get("worst_slack")

    col3.metric(
        "Worst slack",
        f"{slack:.3f} ns" if slack is not None else "Unavailable"
    )

    if critical:
        st.subheader("Critical Path")

        st.write(
            f"**Startpoint:** {critical['startpoint']}"
        )
        st.write(
            f"**Endpoint:** {critical['endpoint']}"
        )
        st.write(
            f"**Path slack:** {critical['slack']} ns"
        )

        with st.expander("Critical path details"):
            st.json(critical)

    st.subheader("Timing Violations")

    violations = results.get("violations", [])

    if violations:
        st.dataframe(
            pd.DataFrame(violations),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.success("No negative-slack paths were found in this report.")

    st.subheader("Optimization Recommendations")

    recommendations = results.get("recommendations", [])

    if recommendations:
        for item in recommendations:
            with st.expander(
                f"{item.get('category', 'Recommendation')} "
                f"— {item.get('severity', 'Information')}"
            ):
                st.write("**Evidence:**", item.get("evidence"))
                st.write("**Suggestion:**", item.get("suggestion"))
                st.write("**Trade-off:**", item.get("tradeoff"))
    else:
        st.info("No recommendations were generated.")


def load_json(path: Path) -> dict | None:
    """Read a JSON file safely."""
    if not path.is_file():
        return None

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read {path.name}: {exc}")
        return None


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

with st.sidebar:
    st.title("🧭 PATHPILOT")

    st.caption(
        "Digital Circuit Timing Analysis "
        "& RTL Optimization Assistant"
    )

    st.divider()

    st.write("**Backend modules**")

    modules = [
        "analysis.parser",
        "analysis.analyzer",
        "analysis.optimizer",
        "analysis.comparator",
        "analysis.pipeline",
        "quartus.runner",
        "quartus.report_extractor",
    ]

    for module in modules:
        try:
            __import__(module)
            st.success(module)
        except Exception as exc:
            st.error(f"{module}: {exc}")


st.title("🧭 PathPilot")
st.caption(
    "Automated RTL Timing Analysis and Optimization Platform"
)

st.write(
    "Analyze digital circuit timing, identify bottlenecks, "
    "compare implementations and inspect Quartus results."
)


# --------------------------------------------------
# DASHBOARD TABS
# --------------------------------------------------

tab1, tab2, tab3, tab4 = st.tabs([
    "Timing Analysis",
    "Report Comparison",
    "Quartus Validation",
    "Saved Results"
])


# ==================================================
# TAB 1: TIMING ANALYSIS
# ==================================================

with tab1:

    st.header("Timing Report Analysis")

    st.write(
        "Upload a supported Quartus timing report "
        "or normalized PathPilot CSV."
    )

    report = st.file_uploader(
        "Upload Timing Report",
        type=["csv", "txt"],
        key="single_report"
    )

    st.caption(
        "Supported: CSV with PathPilot's expected columns, "
        "or native Quartus setup timing TXT reports."
    )

    if st.button(
        "Analyze Timing Report",
        disabled=report is None,
        type="primary"
    ):

        try:
            with tempfile.TemporaryDirectory() as temp_dir:

                report_path = Path(temp_dir) / report.name

                save_upload(report, report_path)

                with st.spinner("Analyzing timing report..."):

                    results = run_analysis(report_path)

                st.session_state["analysis_results"] = results

                st.success("Timing analysis completed!")

        except Exception as exc:
            st.error(f"Analysis failed: {exc}")

    results = st.session_state.get("analysis_results")

    if results:
        show_analysis_results(results)


# ==================================================
# TAB 2: REPORT COMPARISON
# ==================================================

with tab2:

    st.header("Original vs Optimized Timing")

    st.write(
        "Upload the original and optimized timing reports "
        "to compare their timing performance."
    )

    original = st.file_uploader(
        "Original / Baseline Timing Report",
        type=["csv", "txt"],
        key="original_report"
    )

    optimized = st.file_uploader(
        "Optimized / Candidate Timing Report",
        type=["csv", "txt"],
        key="optimized_report"
    )

    if st.button(
        "Compare Timing Reports",
        disabled=original is None or optimized is None,
        type="primary"
    ):

        try:
            with tempfile.TemporaryDirectory() as temp_dir:

                original_path = Path(temp_dir) / (
                    "baseline" + Path(original.name).suffix
                )

                optimized_path = Path(temp_dir) / (
                    "candidate" + Path(optimized.name).suffix
                )

                save_upload(original, original_path)
                save_upload(optimized, optimized_path)

                with st.spinner("Comparing timing reports..."):

                    result = run_comparison(
                        original_path,
                        optimized_path
                    )

                st.session_state["report_comparison"] = result

                st.success("Report comparison completed!")

        except Exception as exc:
            st.error(f"Comparison failed: {exc}")

    comparison_result = st.session_state.get("report_comparison")

    if comparison_result:

        comparison = comparison_result["comparison"]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Original worst slack",
            f"{comparison['original_worst_slack']:.3f} ns"
        )

        col2.metric(
            "Optimized worst slack",
            f"{comparison['optimized_worst_slack']:.3f} ns"
        )

        col3.metric(
            "Slack improvement",
            f"{comparison['slack_improvement']:.3f} ns"
        )

        st.subheader("Comparison Details")
        st.json(comparison)

        st.subheader("Recommendations for Original Design")
        for rec in comparison_result["original"]["recommendations"]:
            st.write(
                f"**{rec['category']}:** {rec['suggestion']}"
            )

        st.subheader("Recommendations for Optimized Design")
        for rec in comparison_result["optimized"]["recommendations"]:
            st.write(
                f"**{rec['category']}:** {rec['suggestion']}"
            )


# ==================================================
# TAB 3: QUARTUS VALIDATION
# ==================================================

with tab3:

    st.header("Automated Quartus Compilation")

    st.write(
        "Compile the existing baseline RCA and candidate CLA "
        "projects using the local Quartus installation."
    )

    quartus_ready = (
        shutil.which("quartus_sh") is not None
        and shutil.which("quartus_sta") is not None
    )

    if quartus_ready:

        st.success("Quartus command-line tools detected.")

    else:

        st.warning(
            "Quartus was not detected. "
            "Live compilation is available only on a computer "
            "where Quartus is installed and configured."
        )

    st.warning(
        "This operation recompiles both projects and may take time. "
        "Their device and timing constraints must match."
    )

    if st.button(
        "Run RCA and CLA Through Quartus",
        disabled=not quartus_ready,
        type="primary"
    ):

        results = {}

        projects = [
            (
                "Baseline RCA",
                BASELINE_DIR,
                "PATHPILOT_RCA",
                BASELINE_REPORTS
            ),
            (
                "Candidate CLA",
                CANDIDATE_DIR,
                "PATHPILOT_CLA",
                CANDIDATE_REPORTS
            )
        ]

        for label, project_dir, project_name, report_dir in projects:

            try:
                with st.spinner(f"Running {label}..."):

                    result = run_existing_project(
                        project_dir=project_dir,
                        project_name=project_name,
                        report_dir=report_dir
                    )

                results[label] = result

            except Exception as exc:

                st.error(f"{label} failed: {exc}")
                results[label] = {"error": str(exc)}

        st.session_state["quartus_results"] = results

        baseline = results.get("Baseline RCA", {})
        candidate = results.get("Candidate CLA", {})

        if baseline.get("metrics") and candidate.get("metrics"):

            measured_comparison = compare_metrics(
                baseline["metrics"],
                candidate["metrics"]
            )

            output_dir = ROOT / "outputs"
            output_dir.mkdir(exist_ok=True)

            COMPARISON_FILE.write_text(
                json.dumps(measured_comparison, indent=2),
                encoding="utf-8"
            )

            st.session_state["live_comparison"] = measured_comparison

            st.success("Both projects completed and metrics were compared.")

        else:
            st.error(
                "A complete comparison could not be generated. "
                "Inspect the project logs."
            )

    quartus_results = st.session_state.get("quartus_results")

    if quartus_results:

        for name, result in quartus_results.items():

            with st.expander(name):

                if result.get("error"):
                    st.error(result["error"])
                    continue

                st.json(result["run"])

                if result.get("metrics"):
                    st.write("Extracted metrics:")
                    st.json(result["metrics"])

    live_comparison = st.session_state.get("live_comparison")

    if live_comparison:
        st.subheader("Live Quartus Comparison")
        st.json(live_comparison)


# ==================================================
# TAB 4: SAVED RESULTS
# ==================================================

with tab4:

    st.header("Saved Quartus Experiment Results")

    baseline_metrics = load_json(
        BASELINE_REPORTS / "pathpilot_metrics.json"
    )

    candidate_metrics = load_json(
        CANDIDATE_REPORTS / "pathpilot_metrics.json"
    )

    comparison = load_json(COMPARISON_FILE)

    if baseline_metrics and candidate_metrics:

        base_fitter = baseline_metrics.get("fitter", {})
        cand_fitter = candidate_metrics.get("fitter", {})

        base_timing = baseline_metrics.get("timing", {})
        cand_timing = candidate_metrics.get("timing", {})

        st.subheader("Implementation Comparison")

        col1, col2 = st.columns(2)

        col1.metric(
            "Baseline Setup Slack",
            f"{base_timing.get('worst_setup_slack_ns', 0):.3f} ns"
        )

        col2.metric(
            "Candidate Setup Slack",
            f"{cand_timing.get('worst_setup_slack_ns', 0):.3f} ns"
        )

        col1.metric(
            "Baseline Logic Resources",
            base_fitter.get("logic_resources_used", "N/A")
        )

        col2.metric(
            "Candidate Logic Resources",
            cand_fitter.get("logic_resources_used", "N/A")
        )

        chart_data = pd.DataFrame({
            "Implementation": ["RCA", "CLA"],
            "Logic Resources": [
                base_fitter.get("logic_resources_used"),
                cand_fitter.get("logic_resources_used")
            ],
            "Registers": [
                base_fitter.get("registers"),
                cand_fitter.get("registers")
            ]
        })

        st.subheader("Resource Comparison")

        fig = px.bar(
            chart_data,
            x="Implementation",
            y=["Logic Resources", "Registers"],
            barmode="group",
            title="Baseline vs Candidate Resource Usage"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Current Comparison Recommendation")

        if comparison:
            st.write(comparison.get("recommendation"))

            with st.expander("Complete comparison JSON"):
                st.json(comparison)

            st.download_button(
                "Download Comparison JSON",
                data=json.dumps(comparison, indent=2),
                file_name="baseline_vs_candidate.json",
                mime="application/json"
            )

        st.subheader("Design Information")

        st.write({
            "Quartus Version": base_fitter.get("quartus_version"),
            "FPGA Family": base_fitter.get("family"),
            "Device": base_fitter.get("device")
        })

    else:

        st.info(
            "Saved Quartus metrics were not found. "
            "Run the Quartus validation tab first."
        )


st.divider()

st.caption(
    "PathPilot | Automated RTL Timing Analysis and Optimization Platform"
)
