"""Create a local virtual environment, install pinned packages, then run the app."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true')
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
    subprocess.run([str(interpreter), '-m', 'pip', 'install', '-r', str(root / 'requirements.txt')], check=True)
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
