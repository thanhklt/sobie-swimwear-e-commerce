# N02 — GET /portal/inventory/suppliers/new

Coverage: UC-32 AC-1,2. Authority: Inventory Todoist endpoint N02 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=suppliers`). HTMX responses render `inventory/portal/_content.html`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_suppliers

    Browser->>Router: supplier_new() — GET /portal/inventory/suppliers/new
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _render(request, "supplier_form", {supplier: {}, form: {}})
    Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
    Note over Router: Không gọi service, không truy cập DB
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

render empty supplier form.
