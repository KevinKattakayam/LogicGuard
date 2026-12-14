"""Sequential, bounded, defect-informed upstream reproduction only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parents[1]
REVISIONS = {
    "A": "2ea0c35cfaa390d738858f13b7a32c9d46cea9d3",
    "B": "49206906267eaba5c216cd5756b0987605a71e50",
    "C": "c818efbe5bee479ff1ea93667bcdfec6e7b7c547",
}
URL = "https://github.com/django-oscar/django-oscar.git"
HISTORIES = ("single", "both", "repeat", "status_only", "reopen", "partial")


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True)
    args = parser.parse_args()
    evidence = Path(args.evidence).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    if any(evidence.iterdir()):
        raise SystemExit("Use a new empty evidence directory; never overwrite previous evidence")
    summary = {"status": "admission_in_progress", "revisions": REVISIONS, "cases": [],
               "failures": [], "runner": os.environ.get("RUNNER_OS", "local"),
               "experiment_commit": os.environ.get("GITHUB_SHA", "unbound"),
               "classification": "assisted retrospective; no LogicGuard execution"}
    exit_code = 1
    try:
        with tempfile.TemporaryDirectory(prefix="oscar-pilot-") as folder:
            work = Path(folder)
            home = work / "home"
            home.mkdir()
            # No user-provided secrets, checkout credentials or inherited Actions tokens
            # are deliberately passed to source/dependency subprocesses.
            env = {"PATH": os.environ["PATH"], "HOME": str(home), "LANG": "C.UTF-8",
                   "LC_ALL": "C.UTF-8", "TZ": "UTC", "PYTHONHASHSEED": "0",
                   "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
                   "PIP_CONFIG_FILE": os.devnull, "GIT_CONFIG_GLOBAL": os.devnull,
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
                   "PILOT_SCRATCH": str(work)}

            def run(label, argv, cwd=work, environ=env, limit=150):
                path = evidence / (label + ".log")
                with path.open("w", encoding="utf-8") as log:
                    log.write("COMMAND: " + json.dumps([str(x) for x in argv]) + "\n")
                    log.flush()
                    p = subprocess.run([str(x) for x in argv], cwd=cwd, env=environ,
                                       stdout=log, stderr=subprocess.STDOUT, timeout=limit)
                    log.write("\nEXIT: " + str(p.returncode) + "\n")
                if p.returncode:
                    raise RuntimeError(label + " exited " + str(p.returncode))
                return path

            if sys.version_info[:2] != (3, 11):
                raise RuntimeError("Python 3.11 required")
            run("python", [sys.executable, "-VV"])
            run("resources", ["sh", "-c", "df -h .; free -m; uname -a"])
            gitdir = work / "upstream"
            run("git-clone", ["git", "-c", "credential.helper=", "clone",
                             "--filter=blob:none", "--no-checkout", URL, gitdir], limit=150)
            run("git-fetch", ["git", "-C", gitdir, "fetch", "--no-tags", "origin", *REVISIONS.values()])
            for a, b in (("A", "B"), ("B", "C")):
                run("ancestry-" + a + b, ["git", "-C", gitdir, "merge-base", "--is-ancestor",
                                          REVISIONS[a], REVISIONS[b]])
            sources = {}
            for label, sha in REVISIONS.items():
                src = work / ("source-" + label)
                run("checkout-" + label, ["git", "-C", gitdir, "worktree", "add", "--detach", src, sha])
                actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src, env=env, text=True).strip()
                if actual != sha:
                    raise RuntimeError("Source identity mismatch")
                run("commit-" + label, ["git", "show", "-s", "--format=fuller", sha], cwd=src)
                run("source-diff-initial-" + label, ["git", "diff", "--exit-code", "HEAD"], cwd=src)
                sources[label] = src
            run("revision-history", ["git", "-C", gitdir, "log", "--oneline", REVISIONS["A"] + ".." + REVISIONS["C"]])
            venv = work / "venv"
            run("venv", [sys.executable, "-m", "venv", venv])
            py = venv / "bin" / "python"
            run("dependency-install", [py, "-m", "pip", "install", "--no-input", "--disable-pip-version-check",
                                       "--no-cache-dir", "--retries", "1", "--timeout", "20",
                                       "-r", ROOT / "requirements.txt"], limit=240)
            run("pip-check", [py, "-m", "pip", "check"])
            freeze = subprocess.check_output([str(py), "-m", "pip", "freeze", "--all"],
                                             cwd=work, env=env, text=True, timeout=30)
            (evidence / "pip-freeze.txt").write_text(freeze, encoding="utf-8")

            def target_env(label, db):
                src = sources[label]
                return dict(env, PYTHONPATH=os.pathsep.join(map(str, (ROOT / "scripts", src / "src", src))),
                            DJANGO_SETTINGS_MODULE="pilot_settings", DATABASE_ENGINE="django.db.backends.sqlite3",
                            DATABASE_NAME=str(db), PILOT_SOURCE=str(src), PILOT_REVISION=REVISIONS[label])

            def migrate(label, db, tag):
                run(tag + "-migrate", [py, "-m", "django", "migrate", "--noinput", "--run-syncdb", "--verbosity", "0"],
                    cwd=sources[label], environ=target_env(label, db))
                run(tag + "-migration-list", [py, "-m", "django", "showmigrations", "order"],
                    cwd=sources[label], environ=target_env(label, db))

            def probe(label, db, tag, mode, history=None):
                out = evidence / (tag + ".json")
                argv = [py, ROOT / "scripts" / "probe.py", mode, "--output", out]
                if history:
                    argv += ["--history", history]
                run(tag, argv, cwd=sources[label], environ=target_env(label, db), limit=60)
                return json.loads(out.read_text(encoding="utf-8"))

            summary["status"] = "execution_in_progress"
            for label in REVISIONS:
                db = work / ("base-" + label + ".sqlite3")
                migrate(label, db, "base-" + label)
                # Common unmodified upstream test as an admission/control check.
                testdb = work / ("upstream-control-" + label + ".sqlite3")
                run("upstream-control-" + label,
                    [py, "-m", "django", "test",
                     "tests.integration.order.test_event_handler.TestEventHandler.test_cancel_stock_allocations_track_stock_on",
                     "--noinput", "--verbosity", "1"],
                    cwd=sources[label], environ=target_env(label, testdb))
            for rep in (1, 2):
                seeds = {}
                # Each repetition constructs two genuine orders afresh on a pristine DB.
                for label in REVISIONS:
                    tag = "native-" + label + "-r" + str(rep)
                    seed = work / (tag + ".sqlite3")
                    shutil.copy2(work / ("base-" + label + ".sqlite3"), seed)
                    probe(label, seed, tag + "-seed", "seed")
                    seeds[label] = seed

                def exercise(label, seed, family, histories):
                    for history in histories:
                        tag = family + "-" + label + "-r" + str(rep) + "-" + history
                        db = work / (tag + ".sqlite3")
                        shutil.copy2(seed, db)
                        try:
                            result = probe(label, db, tag, "history", history)
                        except Exception as exc:
                            summary["failures"].append({"case": tag, "error": str(exc)})
                            continue
                        summary["cases"].append({"case": tag, "revision": label, "family": family,
                                                 "history": history, "repeat": rep,
                                                 "assessment": result["assessment"],
                                                 "record": tag + ".json"})
                for label in REVISIONS:
                    exercise(label, seeds[label], "native", HISTORIES)
                # Authentic migration from the pre-change fixture, not edited null fields.
                for label in ("B", "C"):
                    tag = "legacy-" + label + "-r" + str(rep)
                    db = work / (tag + ".sqlite3")
                    shutil.copy2(seeds["A"], db)
                    try:
                        migrate(label, db, tag)
                        exercise(label, db, "legacy", ("single", "repeat"))
                    except Exception as exc:
                        summary["failures"].append({"case": tag, "error": str(exc)})
            for label, src in sources.items():
                run("source-diff-final-" + label, ["git", "diff", "--exit-code", "HEAD"], cwd=src)

            def comparable(record):
                data = json.loads((evidence / record).read_text(encoding="utf-8"))
                return {"initial": data["initial"], "steps": data["steps"],
                        "assessment": data["assessment"], "completed_history": data["completed_history"]}

            groups = {}
            for case in summary["cases"]:
                key = "/".join((case["family"], case["revision"], case["history"]))
                groups.setdefault(key, []).append(case)
            summary["replay"] = [
                {"group": key, "observations_equal": len(cases) == 2 and
                 comparable(cases[0]["record"]) == comparable(cases[1]["record"])}
                for key, cases in sorted(groups.items())
            ]
            # 3 revisions x 6 native histories x 2 + 2 revisions x 2 legacy histories x 2.
            summary["expected_case_records"] = 44
            summary["status"] = ("observations_collected_review_required"
                                 if not summary["failures"] and len(summary["cases"]) == 44
                                 and all(g["observations_equal"] for g in summary["replay"])
                                 else "incomplete_or_unstable")
            exit_code = 0 if summary["status"] == "observations_collected_review_required" else 1
    except Exception as exc:
        summary["failures"].append({"stage": summary["status"], "error": str(exc)})
        summary["status"] = "blocked_or_incomplete"
        (evidence / "failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        dump(evidence / "summary.json", summary)
        paths = sorted(p for p in evidence.iterdir() if p.is_file() and p.name != "SHA256SUMS")
        (evidence / "SHA256SUMS").write_text(
            "".join(hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n" for p in paths),
            encoding="utf-8")
    print(json.dumps({"status": summary["status"], "cases": len(summary["cases"]),
                      "failures": summary["failures"]}, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
