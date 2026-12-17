"""CloudWatch Embedded Metric Format lines for the Lex bridge (namespace KEYSAI)."""

from __future__ import annotations

import json
import os
import sys
import time


def emit(metrics: dict[str, float], **properties) -> None:
    record = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [{
                "Namespace": os.environ.get("METRIC_NAMESPACE", "KEYSAI"),
                "Dimensions": [["Service"]],
                "Metrics": [{"Name": name, "Unit": "Milliseconds" if name.endswith("Ms") else "Count"} for name in metrics],
            }],
        },
        "Service": "keysai-bridge",
        **metrics,
        **properties,
    }
    sys.stdout.write(json.dumps(record, default=str) + "\n")
    sys.stdout.flush()
