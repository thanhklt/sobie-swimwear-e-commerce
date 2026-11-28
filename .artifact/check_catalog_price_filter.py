"""Self-check for the approved UC-10/11 price range; no database writes."""
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.modules.catalog import service
from app.modules.catalog.schemas import CatalogError, price_range

assert price_range('', '') == (None, None)
assert price_range('0', '999999999999') == (0, 999999999999)
assert price_range('300000', '') == (300000, None)
for minimum, maximum in [('-1',''), ('1.5',''), ('abc',''), ('1000000000000',''), ('400000','300000')]:
    try:
        price_range(minimum, maximum)
    except CatalogError as exc:
        assert exc.status == 400
    else:
        raise AssertionError((minimum, maximum))

@asynccontextmanager
async def unit():
    yield None

async def check():
    products = [{'product_id': f'SP-{i:04}', 'min_price': 300000, 'max_price': 500000} for i in range(1,14)]
    products += [{'product_id':'SP-0014', 'min_price':500000, 'max_price':500000}]
    taxa = {kind: [] for kind in ('categories','collections','genders','colors','sizes')}
    with patch.object(service,'unit',unit), patch.object(service,'taxonomies',AsyncMock(return_value=taxa)), patch.object(service.repo,'products',AsyncMock(return_value=products)):
        first = await service.listing({'min_price':'300000','max_price':'300000'})
        second = await service.listing({'min_price':'300000','max_price':'300000','page':'2'})
        assert (first['total'],first['pages'],len(first['items']),len(second['items'])) == (13,2,12,1)
        assert first['price_filter'] == {'min':300000,'max':500000}
        assert second['filters']['min_price'] == 300000
        empty = await service.listing({'min_price':'400000','max_price':'499999'})
        assert empty['total'] == 0 and empty['pages'] == 0
        unbounded = await service.listing({})
        assert unbounded['total'] == 14
        upper = await service.listing({'max_price':'300000'})
        assert upper['total'] == 13
    print('Price range validation, inclusive bounds and pagination self-check passed')

asyncio.run(check())
