# UC-09 / BR-002 — Làm mới top bán chạy trong tuần

```mermaid
sequenceDiagram
    participant App as app.main.life_span
    participant Job as reporting.jobs
    participant S as reporting.services.top_sellers
    participant OS as ordering.services.sales_stats
    participant OR as ordering.repository.stats
    participant CL as catalog.services.lookups
    participant CV as catalog.repository.variants
    participant DB as PostgreSQL
    participant Redis as Redis
    App->>Job: start_top_sellers_job(session_factory, get_redis) khi TOP_SELLERS_JOB_ENABLED
    Job->>Job: asyncio.create_task(run(), name=refresh-top-sellers)
    loop Chạy ngay, sau đó asyncio.sleep(600) giữa các lượt
        Job->>S: refresh_top_sellers_cache(session_factory, redis_factory())
        S->>S: compute_top_sellers(db, now UTC)
        S->>OS: delivered_variant_sales(db, now trừ 168 giờ)
        OS->>OR: read_delivered_variant_sales(db, since)
        OR->>DB: read_delivered_variant_sales() — SELECT số lượng và mốc giao theo biến thể
        OR-->>S: variant_key, quantity, delivered_at
        S->>CL: product_ids_for_variants(db, variant_keys)
        CL->>CV: read_variants_product_ids(db, variant_keys)
        CV->>DB: read_variants_product_ids() — SELECT variant JOIN product
        S->>S: gộp theo product_id, xếp theo số lượng, mốc giao rồi mã, lấy 15
        S->>Redis: redis.set(TOP_SELLERS_KEY, JSON, ex=TOP_SELLERS_TTL) — service gọi Redis trực tiếp
        opt Lượt chạy bị lỗi
            Job->>Job: logger.exception(...) và tiếp tục lịch
        end
    end
    App->>Job: top_sellers_job.cancel() rồi chờ tác vụ dừng
    App->>Redis: close_redis()
```

Khi đọc, key thiếu, JSON hỏng hoặc Redis lỗi đều chuyển sang truy vấn DB theo cùng cách tính và ghi log. Tác vụ định kỳ là nơi ghi cache.
