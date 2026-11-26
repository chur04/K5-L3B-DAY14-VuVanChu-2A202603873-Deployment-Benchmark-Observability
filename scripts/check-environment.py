"""Check installed dependencies and imports; optionally check running local services."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--services', action='store_true')
    args = parser.parse_args()
    failures = 0
    print(f'Python {sys.version.split()[0]}, os.name={os.name}')
    folders = sorted(p.parent for p in ROOT.glob('**/requirements.txt')
                     if '.venv' not in p.parts)
    for folder in folders:
        relative = folder.relative_to(ROOT).as_posix()
        python = Path(sys.executable)
        if relative == '04-api-gateway/production':
            python = (folder / '.venv/Scripts/python.exe' if os.name == 'nt'
                      else Path(os.environ.get('DAY14_ENV_ROOT', str(Path.home() / '.venvs')))
                      / 'day14-gateway/bin/python')
        module = ('app.main' if (folder / 'app/main.py').exists()
                  else 'app' if (folder / 'app.py').exists() else 'main')
        try:
            result = subprocess.run(
                [str(python), '-c', f'import {module}'], cwd=folder,
                env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONPATH': str(ROOT)},
                capture_output=True, text=True, encoding='utf-8', timeout=30,
            )
            ok = result.returncode == 0
            if not ok:
                print(result.stderr)
        except (OSError, subprocess.TimeoutExpired) as error:
            ok = False
            print(error)
        print(f'{"OK" if ok else "FAIL"} import {relative}')
        failures += not ok
    result = subprocess.run([sys.executable, '-m', 'pip', 'check'])
    failures += result.returncode != 0
    if args.services:
        import httpx
        import redis
        try:
            assert redis.Redis(host='127.0.0.1', port=6379, socket_timeout=5).ping()
            print('OK Redis PING')
        except Exception as error:
            failures += 1
            print(f'FAIL Redis: {error}')
        for url in ('http://localhost:8080/health', 'http://localhost:9090/-/ready',
                    'http://localhost:3000/api/health', 'http://localhost:16686/',
                    'http://localhost:8089/'):
            try:
                with urllib.request.urlopen(url, timeout=10) as response:
                    assert response.status == 200
                print(f'OK {url}')
            except Exception as error:
                failures += 1
                print(f'FAIL {url}: {error}')
        with httpx.Client(base_url='http://localhost:8080', timeout=15) as client:
            try:
                response = client.post('/ask', json={'question': 'What is Docker?'})
                assert response.status_code == 401, response.status_code
                response = client.post('/ask', json={'question': 'What is Docker?'},
                                       headers={'X-API-Key': os.environ.get('AGENT_API_KEY', 'day14-lab-key')})
                assert response.status_code == 200, response.status_code
                assert response.json()['answer']
                print('OK /ask authentication 401 and response 200')
            except Exception as error:
                failures += 1
                print(f'FAIL /ask: {error}')
    print(f'Environment check: {failures} failure(s). Part 6 lab TODOs are assessed separately.')
    return int(failures > 0)


if __name__ == '__main__':
    raise SystemExit(main())
