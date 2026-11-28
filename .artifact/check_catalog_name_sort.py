"""Read-only PostgreSQL self-check of catalog name ordering."""
import asyncio
import sys
import unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database.engine import session_factory, engine
from app.database.transaction import transaction
from app.modules.catalog import repository

def normalized(name):
    value=unicodedata.normalize('NFKD',name.replace(chr(272),'D').replace(chr(273),'d')).lower()
    return ''.join(c for c in value if not unicodedata.combining(c))

async def check():
    try:
        async with session_factory() as db, transaction(db):
            products=await repository.products(db,{'sort':'newest'})
            base=sorted(products,key=lambda row:row['product_id'])
            for order,descending in [('name_asc',False),('name_desc',True)]:
                actual=await repository.products(db,{'sort':order})
                expected=sorted(base,key=lambda row:normalized(row['product_name']),reverse=descending)
                assert [row['product_id'] for row in actual] == [row['product_id'] for row in expected]
        print('A-Z and Z-A ordering self-check passed')
    finally:
        await engine.dispose()
asyncio.run(check())
