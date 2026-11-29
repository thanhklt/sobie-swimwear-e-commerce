"""Check main schema and replacement seed in a disposable PostgreSQL container."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[1]
name = 'sobie-catalog-seedcheck-' + secrets.token_hex(4)
env = os.environ.copy()
env['POSTGRES_PASSWORD'] = secrets.token_urlsafe(24)

def run(args, **kwargs):
    result = subprocess.run(args, capture_output=True, **kwargs)
    if result.returncode:
        print(result.stderr.decode(errors='replace') if isinstance(result.stderr, bytes) else result.stderr)
        result.check_returncode()
    return result.stdout

run([sys.executable, str(root / 'infra/postgres/seed_catalog_demo.py')])
run(['docker', 'run', '--rm', '-d', '--network', 'none', '--name', name,
     '-e', 'POSTGRES_PASSWORD', '-e', 'POSTGRES_DB=catalog_demo', 'postgres:16-alpine'], env=env)
try:
    for attempt in range(50):
        if subprocess.run(['docker', 'exec', name, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres'], capture_output=True).returncode == 0:
            break
        time.sleep(.5)
    else:
        raise AssertionError('PostgreSQL not ready')
    for path in ('infra/postgres/init.sql', 'infra/postgres/seed.sql', '.artifact/catalog-demo-seed.sql'):
        run(['docker', 'exec', '-i', name, 'psql', '-q', '-v', 'ON_ERROR_STOP=1', '-U', 'postgres', '-d', 'catalog_demo'], input=(root / path).read_bytes())
    query = """SELECT (SELECT count(*) FROM catalog.product),
        (SELECT count(*) FROM catalog.variant), (SELECT count(*) FROM catalog.gallery),
        (SELECT count(*) FROM catalog.category),
        (SELECT count(*) FROM information_schema.columns WHERE table_schema='catalog' AND column_name='variant_color_key'),
        (SELECT count(*) FROM inventory.stock WHERE stock_quantity<>0);"""
    result = run(['docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'catalog_demo', '-At', '-c', query], text=True).strip()
    assert result == '197|501|1241|9|0|0', result
    print('Main schema and replacement seed passed: 197 products, 501 variants, 1241 images, 9 categories; size-only; stock zero')
finally:
    run(['docker', 'rm', '-f', name])
