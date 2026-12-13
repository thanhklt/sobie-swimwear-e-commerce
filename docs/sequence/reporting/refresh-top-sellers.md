# UC-09 / BR-002 — Làm mới top bán chạy trong tuần

```mermaid
sequenceDiagram
    participant App as app.main.life_span
    participant Job as reporting.jobs
    participant Service as reporting.services.top_sellers
    participant Ordering as ordering.facade
    participant Catalog as catalog.facade
    participant Redis
    App->>Job: start_top_sellers_job nếu TOP_SELLERS_JOB_ENABLED
    loop Chạy ngay, sau đó chờ 600 giây giữa các lượt
        Job->>Service: refresh_top_sellers_cache(session_factory, redis)
        Service->>Ordering: delivered_variant_sales(db, now UTC - 168 giờ)
        Note over Ordering: Service gọi Repository để gộp số lượng và mốc giao theo biến thể
        Ordering-->>Service: Số lượng và mốc giao gần nhất của từng biến thể
        Service->>Catalog: product_ids_for_variants(db, variant_keys)
        Catalog-->>Service: Ánh xạ từ biến thể sang mã sản phẩm
        Service->>Service: Gộp theo sản phẩm, xếp theo số lượng, mốc giao rồi mã
        Service->>Redis: SET reporting:top_sellers:week JSON top 15 EX 1800
        opt Lượt chạy bị lỗi
            Service-->>Job: Ngoại lệ
            Job->>Job: Ghi log và tiếp tục lịch
        end
    end
    App->>Job: Cancel và chờ tác vụ dừng
    App->>Redis: Đóng kết nối
```

Khi đọc, key thiếu, JSON hỏng hoặc Redis lỗi đều chuyển sang truy vấn DB theo cùng cách tính và ghi log. Tác vụ định kỳ là nơi ghi cache.
