"""Finds the Flutter version a project pins, and provides that exact SDK.

Deterministic work, done by code rather than by the model:

  detect(target)   reads the version from the project's own files, in order:
                   .fvmrc / .fvm/fvm_config.json, .tool-versions, CI configs
                   (codemagic.yaml, bitbucket-pipelines.yml, .github/workflows,
                   .gitlab-ci.yml), pubspec.yaml environment.flutter, and as a
                   last resort the newest stable Flutter whose Dart SDK
                   satisfies pubspec's environment.sdk.

  ensure(version)  returns an SDK folder for that version: first one already on
                   this machine (harness cache, fvm caches, folders listed in
                   harness.local.json), otherwise a shallow git clone into the
                   harness cache (~/.mobile-agent-harness/flutter/<version>).

A project profile then only says "flutter_version": "3.44.1"; no machine paths.
iOS builds need macOS, so this is a per-version SDK cache rather than a Docker
container (Linux containers cannot run Xcode or the iOS simulator).
"""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from harness import config
from harness.paths import LOCAL_CONFIG

CACHE = Path(os.environ.get('HARNESS_SDK_CACHE', Path.home() / '.mobile-agent-harness' / 'flutter'))
FLUTTER_GIT = 'https://github.com/flutter/flutter.git'
RELEASES = 'https://storage.googleapis.com/flutter_infra_release/releases/releases_{os}.json'

VERSION = r'(\d+\.\d+\.\d+(?:[-+.][\w.]+)?)'


# ---------------------------------------------------------------- detection

def _read(p: Path) -> str:
    try:
        return p.read_text(errors='ignore')
    except OSError:
        return ''


def _ci_files(target: Path) -> List[Path]:
    files = [target / n for n in ('codemagic.yaml', 'bitbucket-pipelines.yml', '.gitlab-ci.yml',
                                  'azure-pipelines.yml', '.circleci/config.yml')]
    wf = target / '.github' / 'workflows'
    if wf.is_dir():
        files += sorted(wf.glob('*.y*ml'))
    return [f for f in files if f.is_file()]


def detect(target: Path) -> Dict[str, str]:
    """Returns {'version', 'source', 'evidence'}; version is '' when nothing pins it."""
    target = Path(target)

    fvmrc = target / '.fvmrc'
    if fvmrc.is_file():
        try:
            v = json.loads(_read(fvmrc)).get('flutter', '')
            if v:
                return {'version': v, 'source': '.fvmrc', 'evidence': f'.fvmrc: "flutter": "{v}"'}
        except json.JSONDecodeError:
            pass
    fvm_old = target / '.fvm' / 'fvm_config.json'
    if fvm_old.is_file():
        v = json.loads(_read(fvm_old) or '{}').get('flutterSdkVersion', '')
        if v:
            return {'version': v, 'source': '.fvm/fvm_config.json', 'evidence': f'flutterSdkVersion: {v}'}

    m = re.search(r'^flutter\s+' + VERSION, _read(target / '.tool-versions'), re.M)
    if m:
        return {'version': m.group(1), 'source': '.tool-versions', 'evidence': m.group(0)}

    ci_patterns = [r'^\s*flutter:\s*["\']?' + VERSION,                     # codemagic: environment.flutter
                   r'flutter[-_]version:\s*["\']?' + VERSION,               # subosito/flutter-action
                   r'cirrusci/flutter:' + VERSION, r'ghcr\.io/cirruslabs/flutter:' + VERSION,
                   r'FLUTTER_VERSION[=:]\s*["\']?' + VERSION]
    for f in _ci_files(target):
        text = _read(f)
        for pat in ci_patterns:
            m = re.search(pat, text, re.M)
            if m:
                return {'version': m.group(1), 'source': str(f.relative_to(target)), 'evidence': m.group(0).strip()}

    pub = _read(target / 'pubspec.yaml')
    env = re.search(r'^environment:\s*\n((?:[ \t]+.*\n?)*)', pub, re.M)
    env_text = env.group(1) if env else ''
    m = re.search(r'^\s+flutter:\s*["\']?' + VERSION + r'["\']?\s*$', env_text, re.M)
    if m:
        return {'version': m.group(1), 'source': 'pubspec.yaml', 'evidence': f'environment.flutter: {m.group(1)}'}

    m = re.search(r'^\s+sdk:\s*["\']?([^"\'\n]+)', env_text, re.M)
    if m:
        constraint = m.group(1).strip()
        v = newest_flutter_for_dart(constraint)
        if v:
            return {'version': v, 'source': 'pubspec.yaml (derived)',
                    'evidence': f'environment.sdk: {constraint} -> newest stable Flutter with a matching Dart'}
    return {'version': '', 'source': '', 'evidence': 'no Flutter version pinned'}


def _parse(v: str) -> Tuple[int, int, int]:
    nums = re.findall(r'\d+', v)[:3]
    return tuple(int(n) for n in nums + ['0'] * (3 - len(nums)))  # type: ignore[return-value]


def satisfies(version: str, constraint: str) -> bool:
    v = _parse(version)
    c = constraint.strip()
    if c.startswith('^'):
        lo = _parse(c[1:])
        hi = (lo[0] + 1, 0, 0) if lo[0] > 0 else (0, lo[1] + 1, 0)
        return lo <= v < hi
    ok = True
    for op, ver in re.findall(r'(>=|<=|>|<|=)?\s*(\d+\.\d+\.\d+)', c):
        t = _parse(ver)
        ok &= {'>=': v >= t, '>': v > t, '<=': v <= t, '<': v < t}.get(op, v == t)
    return ok


def newest_flutter_for_dart(constraint: str) -> str:
    os_name = {'Darwin': 'macos', 'Windows': 'windows'}.get(platform.system(), 'linux')
    try:
        with urllib.request.urlopen(RELEASES.format(os=os_name), timeout=20) as r:
            data = json.load(r)
    except Exception:
        return ''
    stable = [x for x in data.get('releases', []) if x.get('channel') == 'stable' and x.get('dart_sdk_version')]
    for rel in sorted(stable, key=lambda x: _parse(x['version']), reverse=True):
        if satisfies(rel['dart_sdk_version'].split(' ')[0], constraint):
            return rel['version']
    return ''


# ---------------------------------------------------------------- SDK provision

def _flutter_bin(sdk: Path) -> Path:
    return sdk / 'bin' / ('flutter.bat' if os.name == 'nt' else 'flutter')


def sdk_version(sdk: Path) -> str:
    vj = sdk / 'bin' / 'cache' / 'flutter.version.json'
    if vj.is_file():
        try:
            return json.loads(vj.read_text()).get('frameworkVersion', '')
        except json.JSONDecodeError:
            pass
    vf = sdk / 'version'
    return vf.read_text().strip() if vf.is_file() else ''


def _search_dirs() -> List[Path]:
    dirs = [CACHE, Path.home() / 'fvm' / 'versions', Path.home() / '.fvm' / 'versions']
    if LOCAL_CONFIG.is_file():
        cfg = config.load()
        dirs += [Path(os.path.expanduser(d)) for d in cfg.get('flutter_sdk_dirs', [])]
    return [d for d in dirs if d.is_dir()]


def find(version: str) -> Optional[Path]:
    for base in _search_dirs():
        candidates = [base] + [p for p in base.iterdir() if p.is_dir()]
        for sdk in candidates:
            if not _flutter_bin(sdk).is_file():
                continue
            found = sdk_version(sdk)
            # fvm folders are named after the version and may not carry a version file yet.
            if found == version or (not found and sdk.name == version):
                return sdk
    return None


def ensure(version: str, install: bool = True, log=print) -> Path:
    sdk = find(version)
    if sdk:
        return sdk
    if not install:
        raise SystemExit(f'Flutter {version} not found. Run with --install-sdk, or add its folder to '
                         f'"flutter_sdk_dirs" in {LOCAL_CONFIG.name}.')
    import shutil
    dest = CACHE / version
    partial = CACHE / f'.{version}.partial'
    log(f'  installing Flutter {version} into {dest} (shallow clone, ~1-2 GB after first run)')
    CACHE.mkdir(parents=True, exist_ok=True)
    # Install into a temporary folder and rename at the end, so an interrupted
    # install never leaves a half-made SDK that looks usable.
    for leftover in (partial, dest):
        if leftover.exists():
            shutil.rmtree(leftover, ignore_errors=True)
    subprocess.run(['git', 'clone', '--depth', '1', '--branch', version, FLUTTER_GIT, str(partial)], check=True)
    # First run downloads the Dart SDK and engine artifacts.
    subprocess.run([str(_flutter_bin(partial)), '--version'], check=True)
    partial.rename(dest)
    return dest


def bin_dir(version: str, install: bool = True) -> str:
    return str(ensure(version, install).joinpath('bin'))


def default_ios_simulator() -> str:
    """Name of a booted iPhone simulator, else the newest available iPhone ('' off macOS)."""
    if platform.system() != 'Darwin':
        return ''
    try:
        out = subprocess.run(['xcrun', 'simctl', 'list', 'devices', 'available', '--json'],
                             capture_output=True, text=True, timeout=30).stdout
        devices = [d for rt, ds in json.loads(out).get('devices', {}).items() if 'iOS' in rt for d in ds]
    except Exception:
        return ''
    iphones = [d for d in devices if d.get('name', '').startswith('iPhone')]
    booted = [d for d in iphones if d.get('state') == 'Booted']
    pick = booted or iphones
    return pick[-1]['name'] if pick else ''


# ---------------------------------------------------------------- cache lifecycle
#
# Only SDKs under CACHE were installed by the harness, so only those are ever
# deleted. SDKs you installed yourself (fvm, folders in harness.local.json) are
# used read-only and never removed.

def in_cache(sdk: Path) -> bool:
    try:
        Path(sdk).resolve().relative_to(CACHE.resolve())
        return True
    except ValueError:
        return False


def _locks(version: str) -> Path:
    return CACHE / '.locks' / version


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def acquire(version: str) -> Optional[Path]:
    """Marks a cached SDK as in use by this process, so a parallel run's cleanup leaves it alone."""
    sdk = find(version)
    if not sdk or not in_cache(sdk):
        return None
    d = _locks(version)
    d.mkdir(parents=True, exist_ok=True)
    lock = d / str(os.getpid())
    lock.write_text('')
    (sdk / '.harness-last-used').write_text(str(int(__import__('time').time())))
    return lock


def release(lock: Optional[Path]) -> None:
    if lock and lock.exists():
        lock.unlink()


def in_use(version: str) -> bool:
    d = _locks(version)
    if not d.is_dir():
        return False
    live = False
    for lock in d.iterdir():
        if lock.name.isdigit() and _alive(int(lock.name)) and int(lock.name) != os.getpid():
            live = True
        elif not (lock.name.isdigit() and _alive(int(lock.name))):
            lock.unlink()  # stale lock from a crashed run
    return live


def cached() -> List[Dict[str, object]]:
    """SDKs the harness installed: version, path, size in bytes, last used (epoch or None)."""
    rows = []
    if not CACHE.is_dir():
        return rows
    for sdk in sorted(p for p in CACHE.iterdir() if p.is_dir() and not p.name.startswith('.')):
        lu = sdk / '.harness-last-used'
        size = sum(f.stat().st_size for f in sdk.rglob('*') if f.is_file() and not f.is_symlink())
        rows.append({'version': sdk.name, 'path': sdk, 'size': size,
                     'last_used': int(lu.read_text()) if lu.is_file() else None})
    return rows


def remove(version: str, log=print) -> bool:
    import shutil
    sdk = CACHE / version
    if not sdk.is_dir():
        return False
    if in_use(version):
        log(f'  Flutter {version} is in use by another run; kept')
        return False
    shutil.rmtree(sdk)
    log(f'  removed Flutter {version} ({sdk})')
    return True
