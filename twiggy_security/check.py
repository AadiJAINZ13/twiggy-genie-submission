"""Offline security and repository readiness audit."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from .repo import has_secret, suspicious_path, scan


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git",action="store_true",help="Also scan current repository, index and reachable history")
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    try:
        manifest=json.loads((root/"docs/submission_manifest.json").read_text(encoding="utf-8"))
        from twiggy_submission.check import verify_manifest
        n=verify_manifest(root,manifest["sha256"])
        for name in manifest["sha256"]:
            if suspicious_path(name) or has_secret((root/name).read_bytes()):
                raise RuntimeError("Packaged source has a possible private path or credential.")
        print(f"PASS: {n} source files verified and checked for known credential patterns")
        if args.git:
            issues,paths,objects=scan(root)
            print(f"Git scan: {paths} worktree/index paths, {objects} reachable/index objects")
            if issues:
                print("REVIEW REQUIRED:",dict(Counter(issues)))
                return 1
            print("GIT_SECURITY_CHECK_OK")
        else:
            print("Git history not inspected; run with --git in the actual repository.")
        subprocess.run([sys.executable,"-m","unittest","twiggy_security.test_security","twiggy_security.test_boundary","-v"],cwd=root,check=True)
        subprocess.run([sys.executable,"-m","evals.security"],cwd=root,check=True)
        print("FINAL_SECURITY_CHECK_OK")
    except (RuntimeError,ValueError,OSError,subprocess.SubprocessError) as e:
        print("Security check stopped:",str(e),file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
