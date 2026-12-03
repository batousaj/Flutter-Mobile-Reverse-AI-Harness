"""`run.py clean`: delete run workspaces and SDKs the harness installed."""

from __future__ import annotations

import argparse
import shutil

from harness.env import sdk
from harness.paths import ROOT, RUNS_DIR


def cmd_clean(args: argparse.Namespace) -> int:
    """Removes harness-made files only: runs/*/workspace and SDKs under the harness cache."""
    import time
    if args.what in ('workspaces', 'all'):
        freed = 0
        for ws in sorted(RUNS_DIR.glob('*/workspace')) if RUNS_DIR.is_dir() else []:
            size = sum(f.stat().st_size for f in ws.rglob('*') if f.is_file() and not f.is_symlink())
            freed += size
            print(f'  {"would remove" if args.dry_run else "removed"} {ws.relative_to(ROOT)}  ({size / 1e6:.0f} MB)')
            if not args.dry_run:
                shutil.rmtree(ws, ignore_errors=True)
        print(f'[clean] workspaces: {freed / 1e6:.0f} MB {"to free" if args.dry_run else "freed"}')
    if args.what in ('sdk', 'all'):
        rows = sdk.cached()
        if not rows:
            print(f'[clean] no SDK in the harness cache ({sdk.CACHE})')
        now = time.time()
        for r in rows:
            age = (now - r['last_used']) / 86400 if r['last_used'] else None
            chosen = (args.all or args.what == 'all' or (args.version and r['version'] == args.version)
                      or (args.unused is not None and (age is None or age >= args.unused)))
            label = f'Flutter {r["version"]}  {r["size"] / 1e9:.1f} GB  last used ' + \
                    (f'{age:.0f} day(s) ago' if age is not None else 'never')
            if chosen and not args.dry_run:
                sdk.remove(r['version'], log=lambda m: print(f'[clean]{m}'))
            else:
                print(f'  {"would remove" if chosen else "cached"}: {label}')
        if rows and not (args.all or args.version or args.unused is not None or args.what == 'all'):
            print('[clean] nothing removed; add --all, --version <v> or --unused <days>')
    return 0

