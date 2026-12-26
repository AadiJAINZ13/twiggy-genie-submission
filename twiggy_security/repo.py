"""Read-only, bounded release scan. No network, Git writes or secret printing."""
import re
import subprocess
from pathlib import Path, PurePosixPath

MAX_FILE=4*1024*1024
MAX_TOTAL=64*1024*1024
MAX_OBJECTS=5000
PATTERNS=(
    re.compile(rb"gsk_[A-Za-z0-9]{20,}"),
    re.compile(rb"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(rb"AKIA[A-Z0-9]{16}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
)


def suspicious_path(name):
    p=PurePosixPath(name)
    base=p.name.lower()
    return (p.is_absolute() or ".." in p.parts or "\\" in name or
            any(x.lower() in (".venv","__pycache__","node_modules",".git") for x in p.parts)
            or (base.startswith(".env") and base!=".env.example")
            or base.endswith((".zip",".sqlite",".sqlite3",".db",".log",".pyc",".pem",".key",".p12",".pfx"))
            or any(x in base for x in (".sqlite3-",".sqlite-",".db-"))
            or base in ("live_results.json","live_diagnostics.json","hybrid_results.json","llm-results.json","benchmark_live.json"))


def has_secret(raw):
    return any(pattern.search(raw) for pattern in PATTERNS)


def git(root,*args,input=None):
    result=subprocess.run(["git","-C",str(root),*args],input=input,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
    if result.returncode:
        raise RuntimeError("Git command failed; review repository and Git installation.")
    return result.stdout


def scan(root):
    root=Path(root).resolve()
    if Path(git(root,"rev-parse","--show-toplevel").decode().strip()).resolve()!=root:
        raise RuntimeError("Run from the project repository root.")
    issues=[]
    # Redact all matched data and names; only print category/count. No raw values.
    paths=set(x.decode("utf-8","surrogateescape") for x in git(
        root,"ls-files","-z","--cached","--others","--exclude-standard").split(b"\0") if x)
    if len(paths)>MAX_OBJECTS:
        raise RuntimeError("Repository exceeds bounded scan; use a dedicated scanner.")
    remaining=MAX_TOTAL
    def inspect(raw):
        nonlocal remaining
        remaining-=len(raw)
        if remaining<0:
            raise RuntimeError("Repository exceeds bounded scan; use a dedicated scanner.")
        if has_secret(raw):
            issues.append("credential-like content")
    for name in sorted(paths):
        if suspicious_path(name):
            issues.append("private or disallowed path")
            continue
        path=root.joinpath(*PurePosixPath(name).parts)
        if not path.exists():
            continue
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
            issues.append("unscannable path")
        elif path.stat().st_size>MAX_FILE:
            issues.append("oversize file; manual review required")
        else:
            inspect(path.read_bytes())
    # Index blobs: inspect even when the current working copy differs.
    ids=set()
    for record in git(root,"ls-files","--stage","-z").split(b"\0"):
        if not record:
            continue
        header,name=record.split(b"\t",1)
        mode,oid,stage=header.split()
        if mode==b"160000":
            issues.append("submodule requires separate review")
        else:
            ids.add(oid)
    # Reachable refs: detect paths deleted since they were committed.
    history=git(root,"log","--all","--format=","--name-only","-z")
    for name in set(x.strip(b"\n") for x in history.split(b"\0") if x.strip(b"\n")):
        if suspicious_path(name.decode("utf-8","surrogateescape")):
            issues.append("private path in reachable history")
    # Use no object names from Git output, just IDs.
    for line in git(root,"rev-list","--objects","--all","--no-object-names").splitlines():
        ids.add(line)
    if len(ids)>MAX_OBJECTS:
        raise RuntimeError("Repository exceeds bounded scan; use a dedicated scanner.")
    if ids:
        if not all(re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}",x) for x in ids):
            raise RuntimeError("Unexpected Git object ID.")
        raw=git(root,"cat-file","--batch-check",input=b"\n".join(sorted(ids))+b"\n")
        for line in raw.splitlines():
            parts=line.split()
            if len(parts)!=3:
                issues.append("unavailable Git object")
                continue
            oid,kind,size=parts
            if kind!=b"blob":
                continue
            if int(size)>MAX_FILE:
                issues.append("oversize history or index blob; manual review required")
                continue
            inspect(git(root,"cat-file","blob",oid.decode()))
    return issues,len(paths),len(ids)
