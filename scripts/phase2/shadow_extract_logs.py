"""Phase 2 shadow report: keep the numeric part of the container's structured logs.

    docker logs --since 2026-11-25T12:03:00Z --until 2026-12-02T14:45:00Z mnemo-server-mnemo-server-1 2>&1 \\
        | python3 scripts/phase2/shadow_extract_logs.py > ~/mnemo-review/shadow_log_extract.jsonl

Keeps store_complete, lifecycle_check and relation_pending events (ids, numbers,
enums; an allow-list of fields, so no message text), and one count per outbound
(host, HTTP status). The container's logs vanish when it is recreated, so the
extract is what makes the legacy-agreement and latency tables reproducible.
"""
import collections
import json
import re
import sys

KEEP = {
    "store_complete": ("timestamp", "event", "store_id", "agent_id", "atoms_created", "duplicates_merged", "parts",
                       "timings_ms", "relation_mode", "relations", "relations_pending", "relation_budget_exhausted"),
    "lifecycle_check": ("timestamp", "event", "new_atom_id", "candidate_atom_id", "agent_id", "cosine",
                        "llm_relationship", "llm_confidence", "edge_created", "edge_type", "latency_ms", "dlq",
                        "haiku_input_tokens", "haiku_output_tokens"),
    "relation_pending": ("timestamp", "event", "picked", "decided", "still_pending"),
}
http = collections.Counter()
for line in sys.stdin:
    try:
        d = json.loads(line[line.index("{"):])
    except ValueError:
        continue
    if d.get("event") in KEEP:
        print(json.dumps({k: d[k] for k in KEEP[d["event"]] if k in d}))
    elif d.get("logger") == "httpx":
        m = re.search(r"https?://([^/ ]+)/\S* .*?HTTP/\S+ (\d+)", d.get("message", ""))
        if m:
            http[m.group(1), m.group(2)] += 1
for (host, status), n in sorted(http.items()):
    print(json.dumps({"event": "http_count", "host": host, "status": status, "n": n}))
