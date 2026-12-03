"""`run.py` command line: wires each command to its module in harness/commands/."""

from __future__ import annotations

import argparse
from typing import List, Optional

from harness.commands.ask import cmd_ask
from harness.commands.clean import cmd_clean
from harness.commands.info import cmd_list, cmd_show
from harness.commands.init import cmd_init
from harness.commands.report import cmd_report
from harness.commands.run import cmd_run
from harness.commands.setup import cmd_setup
from harness.commands.ui import cmd_ui


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog='run.py', description='Run one harness agent against a source tree.')
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('list', help='list agents').set_defaults(func=cmd_list)

    show = sub.add_parser('show', help='show one agent configuration')
    show.add_argument('agent')
    show.set_defaults(func=cmd_show)

    run = sub.add_parser('run', help='run one agent')
    run.add_argument('agent', help='agent id or part of it, e.g. 01, flutter, unit, ba, guard')
    run.add_argument('--target', help='path to the source code to work on')
    run.add_argument('--task', help="what to do; defaults to the agent's default_task")
    run.add_argument('--input', help='a file (requirement, log) or a previous run folder')
    run.add_argument('--profile', help='project profile JSON, e.g. projects/my-app.json (default: projects/<target folder>.json)')
    run.add_argument('--ref', default='HEAD', help='git ref to check out in the clone')
    run.add_argument('--workspace', help='reuse an already prepared workspace folder')
    run.add_argument('--copy', action='store_true', help='force an isolated clone')
    run.add_argument('--in-place', action='store_true', help='force working directly in --target')
    run.add_argument('--skip-setup', action='store_true', help='do not run the profile setup commands')
    run.add_argument('--model', help='override the agent model')
    run.add_argument('--budget', type=float, help='override max USD for this run')
    run.add_argument('--peer', action='append', help='agent=runs/<id>: which run to ask (default: latest ok run)')
    run.add_argument('--provider', help='AI agent to use: claude-code (default), mock, codex, gemini, ... (see `setup`)')
    run.add_argument('--flutter', help='Flutter version to use, e.g. 3.44.1 (downloaded into the harness cache if missing)')
    run.add_argument('--keep-workspace', action='store_true', help='keep runs/<id>/workspace after the run')
    run.add_argument('--keep-sdk', action='store_true', help='keep the harness-installed Flutter SDK after the run')
    run.add_argument('--dry-run', action='store_true', help='write prompt and command, call nothing')
    run.set_defaults(func=cmd_run)

    q = sub.add_parser('ask', help="ask a question to an agent's finished run (resumes its session)")
    q.add_argument('agent', help='agent to ask, e.g. screen, ba')
    q.add_argument('question')
    q.add_argument('--run', help='run folder to ask (default: from the asker\'s peers, else latest ok run)')
    q.add_argument('--budget', type=float, help='max USD for this answer')
    q.set_defaults(func=cmd_ask)

    i = sub.add_parser('init', help='detect the Flutter version, provide that SDK, and write projects/<name>.json')
    i.add_argument('--target', required=True, help='path to the Flutter project')
    i.add_argument('--name', help='profile name (default: the project folder name)')
    i.add_argument('--flutter', help='override the detected Flutter version')
    i.add_argument('--no-install', action='store_true', help='fail instead of downloading a missing SDK')
    i.add_argument('--provider', help='AI agent to use (see `setup`)')
    i.add_argument('--keep-sdk', action='store_true', help='keep the harness-installed Flutter SDK afterwards')
    i.add_argument('--force', action='store_true', help='overwrite an existing profile (default: write <name>.new.json)')
    i.add_argument('--model', help='override the agent model')
    i.add_argument('--budget', type=float, help='max USD for this run (default 1.5)')
    i.set_defaults(func=cmd_init)

    st = sub.add_parser('setup', help='choose the AI agent (Claude Code, Codex, Gemini, ...) and test it')
    st.add_argument('--provider', help='make this provider the default')
    st.add_argument('--test', metavar='PROVIDER', help='run a tiny request through a provider')
    st.add_argument('--list', action='store_true', help='only list providers')
    st.set_defaults(func=cmd_setup)

    c = sub.add_parser('clean', help='delete run workspaces and/or Flutter SDKs the harness installed')
    c.add_argument('what', choices=['workspaces', 'sdk', 'all'])
    c.add_argument('--all', action='store_true', help='sdk: remove every cached SDK')
    c.add_argument('--version', help='sdk: remove this version')
    c.add_argument('--unused', type=int, metavar='DAYS', help='sdk: remove SDKs not used for DAYS days')
    c.add_argument('--dry-run', action='store_true', help='only show what would be removed')
    c.set_defaults(func=cmd_clean)

    r = sub.add_parser('report', help='(re)build the readable report in out/ for finished runs')
    r.add_argument('runs', nargs='*', help='run folders, e.g. runs/<id>')
    r.add_argument('--all', action='store_true', help='every run in runs/')
    r.set_defaults(func=cmd_report)

    u = sub.add_parser('ui', help='open the desktop app (local server + window)')
    u.add_argument('--port', type=int, default=8765, help='local port (default 8765)')
    u.add_argument('--no-open', action='store_true', help='only start the server, print its address')
    u.set_defaults(func=cmd_ui)

    args = parser.parse_args(argv)
    return args.func(args)

