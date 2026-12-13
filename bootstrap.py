"""Create a local virtual environment, install pinned packages, then run the app."""

import argparse
import hashlib
import json
import platform
import os
from pathlib import Path
import subprocess
import sys
import venv


def bundle(root):
    directory=root/'offline'/'wheels'
    if not directory.is_dir() or sys.implementation.name!="cpython" or sys.version_info[:2]!=(3,15) or sys.platform!="darwin" or platform.machine()!="arm64":
        return None
    lock=json.loads((root/'offline'/'wheel_manifest.json').read_text())["files"]
    if set(p.name for p in directory.iterdir())!=set(lock):
        raise SystemExit("Offline package directory does not match its manifest.")
    for name,expected in lock.items():
        if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=expected:
            raise SystemExit("Offline package failed integrity verification.")
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--offline',action='store_true',help='Install from packaged compatible wheels or a supplied local wheel directory only.')
    parser.add_argument('--wheelhouse',type=Path,help='Local wheels prepared for this Python and platform.')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--database')
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        raise SystemExit('Commonspring needs Python 3.11 or later; Python 3.12 is recommended.')
    root = Path(__file__).resolve().parent
    environment = root / '.venv'
    interpreter = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not interpreter.exists():
        print('Creating the project-local Python environment…', flush=True)
        venv.EnvBuilder(with_pip=True).create(environment)
    wheels=args.wheelhouse or bundle(root)
    local=[]
    if wheels:
        local=['--no-index','--find-links',str(wheels.resolve())]
    elif args.offline:
        local=['--no-index']
        if not os.getenv('PIP_FIND_LINKS'):
            parser.error('This platform needs a matching local --wheelhouse for offline installation.')
    subprocess.run([str(interpreter),'-m','pip','install',*local,'-r',str(root/'requirements.txt')],check=True)
    command = [str(interpreter), str(root / 'run.py'), '--port', str(args.port)]
    if args.demo:
        command.append('--demo')
    if args.database:
        command += ['--database', args.database]
    try:
        subprocess.run(command, cwd=root, check=True)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
