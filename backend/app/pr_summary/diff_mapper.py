"""Extract file-level change information from GitHub patches."""

import re

from ..models.pr_schemas import ChangedFile


def map_changes(files: list[ChangedFile]) -> list[dict]:
    """Collect counts and available hunk context without requiring full patches."""
    changes = []
    for file in files:
        contexts = []
        for line in (file.patch or "").splitlines():
            match = re.match(r"^@@ .*? @@\s*(.*)$", line)
            if match and match.group(1).strip():
                contexts.append(match.group(1).strip()[:160])
        changes.append({
            "path": file.filename,
            "status": file.status,
            "additions": file.additions,
            "deletions": file.deletions,
            "previous_path": file.previous_filename,
            "hunk_context": list(dict.fromkeys(contexts))[:10],
        })
    return changes
