"""Submission check for the Week 2 and Week 3 agent-workflow challenges.

Called by validate_submission.py for teams/challenge_w2/<team> and
teams/challenge_w3/<team>. Reads the files without running them (the auto-merge
job must never execute student code), so it checks structure only:
the right files, valid Python, the class and method the runner calls, and
imports that will resolve when the grader runs the folder.
"""

import ast
import os

MAX_BYTES = 200_000
OPTIONAL = {"reflection.md", "README.md", "notes.md"}
SPEC = {
    "challenge_w2": {"files": {"agent.py": ("SingleAgentResearcher", "solve_research_query")}},
    "challenge_w3": {"files": {"supervisor.py": ("SupervisorOrchestrator", "solve_research_query"),
                               "workers.py": None}},
}
# Modules a submission may import: the kit's helpers, its own workers.py, and the standard library.
LOCAL_MODULES = {"utils", "workers"}


def _parse(path):
    with open(path, encoding="utf-8") as f:
        source = f.read()
    return ast.parse(source, filename=os.path.basename(path))


def _has_method(tree, class_name, method):
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == method
                       for n in node.body)
    return None  # class missing


def _bad_imports(tree):
    import sys
    stdlib = getattr(sys, "stdlib_module_names", set())
    bad = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        for name in names:
            top = name.split(".")[0]
            if top in LOCAL_MODULES or top in stdlib or top == "__future__":
                continue
            bad.append(name)
    return bad


def validate_week(team_dir, challenge):
    """Return (ok, message) for one team folder."""
    spec = SPEC[challenge]
    if not os.path.isdir(team_dir):
        return False, f"{team_dir} is not a folder"
    present = set(os.listdir(team_dir))
    for name in spec["files"]:
        if name not in present:
            return False, f"missing {name} (copy teams/{challenge}/_template/ to start)"
    extra = sorted(p for p in present - set(spec["files"]) - OPTIONAL if not p.startswith("."))
    if extra:
        allowed = ", ".join(sorted(set(spec["files"]) | OPTIONAL))
        return False, f"unexpected file(s) {', '.join(extra)}; a {challenge} folder may only contain {allowed}"

    for name, required in spec["files"].items():
        path = os.path.join(team_dir, name)
        if os.path.getsize(path) > MAX_BYTES:
            return False, f"{name} is larger than {MAX_BYTES // 1000} KB"
        try:
            tree = _parse(path)
        except SyntaxError as e:
            return False, f"{name} has a syntax error on line {e.lineno}: {e.msg}"
        if required:
            class_name, method = required
            found = _has_method(tree, class_name, method)
            if found is None:
                return False, f"{name} must define class {class_name} (the runner calls {class_name}().{method})"
            if not found:
                return False, f"{class_name} in {name} must have a {method}(question, documents) method"
        bad = _bad_imports(tree)
        if any(b.startswith("challenge3") for b in bad):
            return False, f"{name} imports challenge3.workers; use `from workers import ...` instead"
        if bad:
            return False, (f"{name} imports {', '.join(sorted(set(bad)))}; only the standard library, "
                           "utils (gemini_client, retrieval) and workers can be imported")
    return True, f"{challenge} submission looks valid"
