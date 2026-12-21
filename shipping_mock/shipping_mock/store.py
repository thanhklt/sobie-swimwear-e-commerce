"""Kho SQLite độc lập của hệ thống vận chuyển GHTK giả lập (shipping_mock)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import sqlite3

STATUS_LABELS: dict[str, str] = {
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Giao thành công",
    "DELIVERY_FAILED": "Giao không thành công",
    "CANCELLED": "Đã hủy",
}

VISIBLE_STATUSES = frozenset({"AWAITING_PICKUP", "SHIPPING", "DELIVERY_FAILED"})


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path) -> None:
    """Khởi tạo bảng shipments nếu chưa tồn tại."""
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS shipments (
                order_code TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                status_label TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def list_shipments(db_path: Path, *, q: str = "", status: str = "") -> list[dict[str, str]]:
    """Trả danh sách vận đơn đang theo dõi trên GHTK (không có PII/tiền hàng)."""
    init_db(db_path)
    normalized_status = status.strip().upper()
    if normalized_status and normalized_status not in VISIBLE_STATUSES:
        return []
    # Nhân viên hay dán mã kèm "#" (cách Sobie hiển thị) nên bỏ "#" ở đầu trước khi so khớp.
    needle = q.strip().lstrip("#").strip().upper()
    allowed = (normalized_status,) if normalized_status else tuple(sorted(VISIBLE_STATUSES))
    placeholders = ", ".join("?" for _ in allowed)
    query = (
        f"SELECT order_code, status, status_label FROM shipments "
        f"WHERE status IN ({placeholders})"
    )
    params: list[str] = list(allowed)
    if needle:
        query += " AND UPPER(order_code) LIKE ?"
        params.append(f"%{needle}%")
    query += " ORDER BY updated_at DESC, order_code ASC"
    with _connect(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [
        {
            "order_code": row["order_code"],
            "status": row["status"],
            "status_label": STATUS_LABELS.get(row["status"], row["status_label"]),
        }
        for row in rows
    ]


def upsert_handed_off_shipment(db_path: Path, order_code: str) -> dict[str, str]:
    """Lưu hoặc làm mới vận đơn Chờ lấy hàng khi Sobie bàn giao sang GHTK."""
    init_db(db_path)
    code = order_code.strip().upper()
    now = datetime.now(UTC).isoformat()
    label = STATUS_LABELS["AWAITING_PICKUP"]
    with _connect(db_path) as conn:
        existing = conn.execute(
            "SELECT status, status_label FROM shipments WHERE order_code = ?",
            (code,),
        ).fetchone()
        if existing is None or existing["status"] in {"CANCELLED", "AWAITING_PICKUP"}:
            conn.execute(
                """
                INSERT INTO shipments (order_code, status, status_label, created_at, updated_at)
                VALUES (?, 'AWAITING_PICKUP', ?, ?, ?)
                ON CONFLICT(order_code) DO UPDATE SET
                    status = excluded.status,
                    status_label = excluded.status_label,
                    updated_at = excluded.updated_at
                """,
                (code, label, now, now),
            )
            conn.commit()
            return {"order_code": code, "status": "AWAITING_PICKUP", "status_label": label}
        return {
            "order_code": code,
            "status": existing["status"],
            "status_label": STATUS_LABELS.get(existing["status"], existing["status_label"]),
        }


def cancel_shipment(db_path: Path, order_code: str) -> bool:
    """Đánh dấu hủy vận đơn khi Sobie hủy đơn Chờ lấy hàng."""
    init_db(db_path)
    code = order_code.strip().upper()
    now = datetime.now(UTC).isoformat()
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE shipments
            SET status = 'CANCELLED', status_label = ?, updated_at = ?
            WHERE order_code = ? AND status = 'AWAITING_PICKUP'
            """,
            (STATUS_LABELS["CANCELLED"], now, code),
        )
        conn.commit()
        return cursor.rowcount > 0


def apply_shipment_status(db_path: Path, order_code: str, status: str, status_label: str | None = None) -> None:
    """Cập nhật trạng thái vận đơn sau khi webhook Sobie xác nhận hoặc báo xung đột."""
    init_db(db_path)
    code = order_code.strip().upper()
    now = datetime.now(UTC).isoformat()
    label = status_label or STATUS_LABELS.get(status, status)
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO shipments (order_code, status, status_label, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(order_code) DO UPDATE SET
                status = excluded.status,
                status_label = excluded.status_label,
                updated_at = excluded.updated_at
            """,
            (code, status, label, now, now),
        )
        conn.commit()
