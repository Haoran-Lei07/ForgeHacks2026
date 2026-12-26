"""Refresh the checked-in API and wire schemas from the receiving models."""
import json
from forge.api import app
from forge.db import ROOT
from forge.contracts import Job, Report, JobV2, ReportV2


def export(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    export(ROOT / "openapi.json", app.openapi())
    for version, job, report in (("v1", Job, Report), ("v2", JobV2, ReportV2)):
        for name, model in (("job", job), ("report", report)):
            schema = model.model_json_schema()
            for directory in (ROOT / "handoff" / ("v2" if version == "v2" else ""),
                              ROOT.parent / "risk-agent" / version):
                export(directory / f"{name}.schema.json", schema)
