"""Check the two unified diffs without requiring any system patch utility."""
import difflib
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def check(folder):
    directory = ROOT / folder
    patch = ''
    with TemporaryDirectory() as tmp:
        destination = Path(tmp)
        for file in (ROOT / 'starter').glob('*.py'):
            shutil.copyfile(file, destination / file.name)
        for p in sorted((directory / 'answer').glob('*.py')):
            src = destination / p.name
            before = src.read_text().splitlines(True) if src.exists() else []
            after = p.read_text().splitlines(True)
            fromfile = 'a/' + p.name if src.exists() else '/dev/null'
            patch += ''.join(difflib.unified_diff(before, after,
                                                  fromfile=fromfile, tofile='b/' + p.name))
            shutil.copyfile(p, src)
        if patch != (directory / 'changes.patch').read_text():
            raise ValueError('diff does not match overlay')
        print(folder, 'diff matches complete replacement files', flush=True)
        for cmd in (['-B', '-m', 'unittest', '-v'], ['-B', 'workload.py']):
            print('python3', *cmd, flush=True)
            subprocess.run([sys.executable, *cmd], cwd=tmp, check=True)


if __name__ == '__main__':
    check('solution')
    check('trial')
