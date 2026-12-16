"""Generate sample PDF/Excel reports for every report type into reports/samples/."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analytics.bundle import compute_bundle
from reports.report_generator import REPORT_TYPES, generate_report
from utils.data_access import load_tables

if __name__ == "__main__":
    b = compute_bundle(load_tables()); out = Path(__file__).resolve().parents[1] / "reports" / "samples"
    for rt in REPORT_TYPES:
        print(generate_report(rt, b, "pdf", out).name, generate_report(rt, b, "excel", out).name)
