"""Rebuild the offline experiment from any working directory. No hardware loads."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
for folder, scripts in [
    ('linux', ['analysis', 'sensitivity', 'report', 'study', 'study_report', 'verify', 'verify_study']),
    ('linux/supplement', ['evaluate', 'rates', 'adjust', 'publish', 'verify']),
    ('linux/tctl', ['study', 'figures', 'verify']),
    ('mac', ['analyze_mac']),
]:
    for script in scripts:
        print(f'Running {folder}/{script}.py', flush=True)
        subprocess.run([sys.executable, '-X', 'utf8', script+'.py'], cwd=root/folder, check=True)
print('All offline analyses completed.')
