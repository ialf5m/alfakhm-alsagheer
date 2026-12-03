from pathlib import Path
import subprocess
import sys


BASE = Path(__file__).resolve().parent


def main():
    command = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm',
        '--clean',
        '--onefile',
        '--windowed',
        '--name', 'AlfakhmAlSagheer',
        '--icon', str(BASE / 'assets' / 'icon.ico'),
        '--version-file', str(BASE / 'version_info.txt'),
        '--add-data', f'{BASE / "assets"};assets',
        '--distpath', str(BASE / 'dist'),
        '--workpath', str(BASE / 'build'),
        '--specpath', str(BASE / 'build'),
        str(BASE / 'pet.py'),
    ]
    return subprocess.call(command, cwd=str(BASE))


if __name__ == '__main__':
    raise SystemExit(main())
