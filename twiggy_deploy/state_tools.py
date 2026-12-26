"""Create a private recovery snapshot or restore to a NEW database.

No original database is edited. Stop the service before restore/cutover.
"""
import argparse
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from .storage import CATALOGUE, distinct, read_only, validate_schema

EPHEMERAL=("checkout_confirmations","checkout_quotes","sessions")


def copy_state(source,destination):
    source=Path(source).expanduser().resolve()
    destination=Path(destination).expanduser()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Destination already exists.")
    destination=destination.resolve()
    if not source.is_file() or not distinct(source,destination) or not distinct(source,CATALOGUE) or not distinct(destination,CATALOGUE):
        raise ValueError("State files must be separate from the catalogue.")
    if destination.exists() or destination.is_symlink():
        raise ValueError("Destination already exists.")
    if not destination.parent.is_dir():
        raise ValueError("Destination directory must already exist.")
    # The temporary directory is private and on the destination volume.
    with TemporaryDirectory(prefix=".twiggy-state-",dir=destination.parent) as folder:
        stage=Path(folder)/"state.sqlite3"
        with read_only(source) as original:
            validate_schema(original,integrity=True)
            fd=os.open(stage,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            os.close(fd)
            with closing(sqlite3.connect(stage,timeout=2)) as target:
                deadline=monotonic()+15
                def progress(status,remaining,total):
                    if monotonic()>deadline:
                        raise TimeoutError("Snapshot timed out")
                original.backup(target,pages=128,progress=progress,sleep=.05)
                # Verify the snapshot before mutation. Never replay ephemeral consent.
                validate_schema(target,integrity=True)
                target.execute("PRAGMA foreign_keys=ON")
                target.execute("PRAGMA secure_delete=ON")
                with target:
                    for table in EPHEMERAL:
                        target.execute(f"DELETE FROM {table}")
                validate_schema(target,integrity=True)
                for table in EPHEMERAL:
                    if target.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None:
                        raise ValueError("Ephemeral state retained")
                # A single-file snapshot; no sidecar dependencies.
                if target.execute("PRAGMA journal_mode=DELETE").fetchone()!=("delete",):
                    raise ValueError("Snapshot requires single-file journal mode")
        if os.name=="nt":
            stage.rename(destination)  # Windows rename refuses overwrite.
        else:
            os.link(stage,destination)  # Atomic no-overwrite publication.
    return {"snapshot_verified":True,"sessions_and_pending_consent_cleared":True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=("backup","restore-new"))
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--destination",required=True,type=Path)
    args=parser.parse_args()
    try:
        copy_state(args.source,args.destination)
    except (OSError,sqlite3.Error,ValueError,TimeoutError,RuntimeError):
        print("State snapshot failed. Verify private source, database schema and unused destination.",file=sys.stderr)
        return 1
    print("STATE_SNAPSHOT_OK (verified copy; previous sessions and pending checkout consent removed)")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
