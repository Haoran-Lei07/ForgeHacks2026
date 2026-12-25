"""Generate the v1 demo contract bundle without a database."""

import json
from pathlib import Path

from forge.api import app
from forge.contracts import Job, Report
from forge.db import LOCAL, ROOT
from forge.mock_c import simulate

if not LOCAL:
    raise SystemExit("demo only")


def save(path: Path, obj):
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


job = Job.model_validate(json.loads((ROOT / "fixtures/job.json").read_text()))
save(ROOT / "fixtures/report.json", simulate(job).model_dump(mode="json"))
save(ROOT / "openapi.json", app.openapi())
for model in (Job, Report):
    save(
        ROOT / "handoff" / f"{model.__name__.lower()}.schema.json",
        model.model_json_schema(),
    )
