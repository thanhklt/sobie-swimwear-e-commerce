from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import parse_qs, urlencode, urlparse

import pytest

from identity_support import login, post_from_page, signed_in


PORTAL = "/api/v1/identity/portal"


def lock(client, source_page, key, *, action="lock", confirm="yes", **fields):
    path = f"{PORTAL}/accounts/{key}/{action}"
    return post_from_page(client, client.get(source_page, follow_redirects=False), path, confirm=confirm, **fields)


def test_uc08_ac1_ac3_ac4_confirm_cancel_revoke_and_unlock(world):
    world.seed_member("admin@example.com", role="admin", phone="0901000001")
    key = world.seed_member("customer@example.com")
    admin = signed_in(world, "admin@example.com", portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    customer = signed_in(world, "customer@example.com")
    copied = customer.cookies["storefront_session"]
    profile_query = "SELECT account_name, account_email, account_date_of_birth FROM identity.account WHERE account_key = $1"
    original_profile = world.sql(profile_query, key)
    assert lock(admin, path, key, confirm="no").status_code == 303
    assert customer.get("/api/v1/identity/account/profile").status_code == 200
    assert f'action="{PORTAL}/accounts/{key}/lock"' in admin.get(path).text
    response = lock(admin, path, key)
    assert response.status_code == 303 and "Đã khóa tài khoản" in admin.get(response.headers["location"]).text
    assert f'action="{PORTAL}/accounts/{key}/unlock"' in admin.get(path).text
    assert customer.get("/api/v1/identity/account/profile", follow_redirects=False).headers["location"] == "/api/v1/identity/login"
    assert login(world.new_client(), "customer@example.com").status_code == 403
    response = lock(admin, path, key, action="unlock")
    assert response.status_code == 303 and "Đã mở khóa tài khoản" in admin.get(response.headers["location"]).text
    customer.cookies.set("storefront_session", copied, domain="testserver.local", path="/")
    assert customer.get("/api/v1/identity/account/profile", follow_redirects=False).headers["location"] == "/api/v1/identity/login"
    assert login(customer, "customer@example.com").status_code == 303
    assert world.sql(profile_query, key) == original_profile


@pytest.mark.parametrize("group", ["all", "customers"])
def test_uc08_ac1_ac3_ac4_admin_toggles_status_from_account_list(world, group):
    world.seed_member("admin@example.com", role="admin", phone="0901000001")
    key = world.seed_member("customer@example.com")
    admin = signed_in(world, "admin@example.com", portal=True)
    path = f"{PORTAL}/accounts"
    filters = {"group": group, "q": "customer@example.com", "page": "1",
               "role_filter": "customer", "sort": "name_desc"}
    page = f"{path}?{urlencode(filters)}"
    lock_path = f"{PORTAL}/accounts/{key}/lock"
    unlock_path = f"{PORTAL}/accounts/{key}/unlock"
    fields = filters | {"source": "accounts", "view": "accounts", "status": "all"}

    listing = admin.get(page)
    assert f'action="{lock_path}"' not in listing.text
    selected = f"{page}&selected={key}"
    assert f'href="{selected.replace("&", "&amp;")}"' in listing.text
    detail = admin.get(selected)

    for action, confirm, result in (("lock", "no", None), ("lock", "yes", "locked"),
                                    ("unlock", "yes", "unlocked")):
        action_path = lock_path if action == "lock" else unlock_path
        assert f'action="{action_path}"' in detail.text
        for name, value in fields.items():
            assert f'type="hidden" name="{name}" value="{value}"' in detail.text
        response = post_from_page(admin, detail, action_path, confirm=confirm, **fields)
        assert response.status_code == 303
        destination = urlparse(response.headers["location"])
        expected = filters | {"status": "all", "selected": str(key)}
        if result:
            expected["lock"] = result
        assert destination.path == path
        assert parse_qs(destination.query) == {name: [value] for name, value in expected.items()}
        detail = admin.get(response.headers["location"])
        assert detail.status_code == 200
        assert 'class="is-selected"' in detail.text
        assert detail.text.count("Đã khóa tài khoản") == int(result == "locked")
        assert detail.text.count("Đã mở khóa tài khoản") == int(result == "unlocked")
    assert f'action="{lock_path}"' in detail.text


@pytest.mark.parametrize("status,action", [("active", "lock"), ("locked", "unlock")])
def test_uc08_ac1_ac3_last_filtered_page_returns_to_remaining_accounts(world, status, action):
    world.seed_member("admin@example.com", role="admin", phone="0901000001")
    admin = signed_in(world, "admin@example.com", portal=True)
    for i in range(21):
        key = world.seed_member(f"customer{i}@example.com", status=status.upper(), password=False,
                                google_sub=f"customer-{i}")
    filters = {"group": "all", "q": "", "role_filter": "customer", "status": status,
               "sort": "name_asc", "page": "2"}
    path = f"{PORTAL}/accounts"
    listing = admin.get(path, params=filters | {"selected": str(key)})
    assert listing.text.count("data-account-row") == 1
    assert 'class="is-selected"' in listing.text
    response = post_from_page(admin, listing, f"{path}/{key}/{action}", source="accounts",
                              view="accounts", confirm="yes", **filters)
    assert response.status_code == 303
    updated = admin.get(response.headers["location"])
    assert updated.status_code == 200
    assert updated.text.count("data-account-row") == 20
    assert "Danh sách tài khoản, trang 1" in updated.text
    assert "Không tìm thấy tài khoản" not in updated.text


def test_uc08_ac2_admin_lock_revokes_employee_portal_session(world):
    world.seed_member("admin@example.com", role="admin", phone="0901000001")
    employee_key = world.seed_member("staff@example.com", role="employee", phone="0981234567")
    admin = signed_in(world, "admin@example.com", portal=True)
    employee = signed_in(world, "staff@example.com", portal=True)
    assert employee.get(f"{PORTAL}/customers").status_code == 200

    response = lock(admin, f"{PORTAL}/accounts/{employee_key}/edit", employee_key)
    assert response.status_code == 303
    revoked = employee.get(f"{PORTAL}/customers", follow_redirects=False)
    assert revoked.status_code == 303 and revoked.headers["location"] == f"{PORTAL}/login"


def test_uc08_ac5_ac7_admin_can_lock_self_only_with_another_active_admin(world):
    key = world.seed_member("admin@example.com", role="admin", phone="0901000001")
    admin = signed_in(world, "admin@example.com", portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    assert lock(admin, path, key).status_code == 400
    assert admin.get(path).status_code == 200
    rejected = lock(admin, f"{PORTAL}/accounts", key, source="accounts", page="1")
    assert rejected.status_code == 400
    assert "Hệ thống phải còn ít nhất một Admin đang hoạt động" in rejected.text
    assert admin.get(f"{PORTAL}/accounts").status_code == 200
    world.seed_member("other@example.com", role="admin", phone="0901000002")
    response = lock(admin, path, key)
    assert response.status_code == 303 and response.headers["location"] == "/api/v1/identity/portal/login?locked=1"
    assert login(admin, "admin@example.com", portal=True).status_code == 403
    other = signed_in(world, "other@example.com", portal=True)
    assert lock(other, path, key, action="unlock").status_code == 303
    assert login(admin, "admin@example.com", portal=True).status_code == 303


def test_uc08_ac6_ac8_ac9_employee_can_only_lock_unlock_customer(world):
    admin_key = world.seed_member("admin@example.com", role="admin", phone="0901000001")
    staff_key = world.seed_member("staff@example.com", role="employee", phone="0981234567")
    customer_key = world.seed_member("customer@example.com")
    staff = signed_in(world, "staff@example.com", portal=True)
    page = f"/api/v1/identity/portal/customers/{customer_key}"
    customers = [signed_in(world, "customer@example.com") for _ in range(2)]
    copied = customers[0].cookies["storefront_session"]
    profile_query = "SELECT account_name, account_email, account_date_of_birth FROM identity.account WHERE account_key = $1"
    original_profile = world.sql(profile_query, customer_key)
    assert all(client.get("/api/v1/identity/account/profile").status_code == 200 for client in customers)
    assert lock(staff, page, admin_key).status_code == 403
    assert lock(staff, page, staff_key).status_code == 403
    assert lock(staff, page, customer_key).status_code == 303
    for customer in customers:
        revoked = customer.get("/api/v1/identity/account/profile", follow_redirects=False)
        assert revoked.status_code == 303 and revoked.headers["location"] == "/api/v1/identity/login"
    assert 'Mở khóa tài khoản' in staff.get(page).text
    assert f'action="{PORTAL}/accounts/{customer_key}/unlock"' in staff.get(page).text
    assert lock(staff, page, customer_key, action="unlock", confirm="no").status_code == 303
    assert login(world.new_client(), "customer@example.com").status_code == 403
    response = lock(staff, page, customer_key, action="unlock")
    assert response.status_code == 303 and response.headers["location"] == f"{page}?lock=unlocked"
    assert "Đã mở khóa tài khoản." in staff.get(response.headers["location"]).text
    customers[0].cookies.set("storefront_session", copied, domain="testserver.local", path="/")
    assert customers[0].get("/api/v1/identity/account/profile", follow_redirects=False).headers["location"] == "/api/v1/identity/login"
    assert login(customers[0], "customer@example.com").status_code == 303
    assert world.sql(profile_query, customer_key) == original_profile


@pytest.mark.parametrize("role", ["admin", "employee"])
def test_uc08_ac6_employee_cannot_unlock_internal_account(world, role):
    key = world.seed_member("internal@example.com", role=role, phone="0901000001", status="LOCKED")
    world.seed_member("staff@example.com", role="employee", phone="0901000002")
    staff = signed_in(world, "staff@example.com", portal=True)
    before = world.sql("SELECT * FROM identity.account WHERE account_key = $1", key)
    assert lock(staff, f"{PORTAL}/customers", key, action="unlock").status_code == 403
    assert world.sql("SELECT * FROM identity.account WHERE account_key = $1", key) == before


@pytest.mark.parametrize("status", ["all", "locked"])
def test_uc08_ac9_employee_sees_unlocked_customer_after_unlock_from_list(world, status):
    world.seed_member("staff@example.com", role="employee", phone="0901000001")
    other = world.seed_member("other@example.com", status="LOCKED")
    key = world.seed_member("customer@example.com", status="LOCKED")
    staff = signed_in(world, "staff@example.com", portal=True)
    listing = f"{PORTAL}/customers"
    params = {"q": "Sobie Test", "status": status, "page": "1"}
    page = staff.get(listing, params=params)
    path = f"{PORTAL}/accounts/{key}/unlock"
    assert f'action="{path}"' in page.text
    assert "Xác nhận mở khóa" in page.text
    cancelled = post_from_page(staff, page, path, source="customers", confirm="no", **params)
    assert cancelled.status_code == 303
    assert "lock=" not in cancelled.headers["location"]
    assert f'action="{path}"' in staff.get(cancelled.headers["location"]).text
    response = post_from_page(staff, page, path, source="customers", confirm="yes", **params)
    assert response.status_code == 303
    destination = urlparse(response.headers["location"])
    assert destination.path == listing
    assert parse_qs(destination.query) == {name: [value] for name, value in (params | {"selected": str(key), "lock": "unlocked"}).items()}

    after_unlock = staff.get(response.headers["location"], follow_redirects=False)
    if status == "all":
        assert after_unlock.context["selected_key"] == str(key)
        assert after_unlock.context["unlocked"] and not after_unlock.context["locked"]
    else:
        assert after_unlock.status_code == 303
        destination = urlparse(after_unlock.headers["location"])
        assert destination.path == f"{listing}/{key}"
        assert parse_qs(destination.query) == {name: [value] for name, value in (params | {"lock": "unlocked"}).items()}
        after_unlock = staff.get(after_unlock.headers["location"])
        assert after_unlock.context["account"]["key"] == key
        assert after_unlock.context["account"]["status"] == "ACTIVE"
        filtered = staff.get(after_unlock.context["list_url"])
        assert filtered.context["selected_key"] == str(other)
        assert "Đã mở khóa tài khoản." not in filtered.text

    assert after_unlock.status_code == 200
    assert after_unlock.text.count("Đã mở khóa tài khoản.") == 1
    assert "Đã khóa tài khoản." not in after_unlock.text
    assert f'action="{PORTAL}/accounts/{key}/lock"' in after_unlock.text
    assert login(world.new_client(), "customer@example.com").status_code == 303


@pytest.mark.parametrize("status", ["all", "active"])
def test_uc08_ac8_employee_sees_locked_customer_after_lock_from_list(world, status):
    world.seed_member("staff@example.com", role="employee", phone="0901000001")
    other = world.seed_member("other@example.com")
    key = world.seed_member("customer@example.com")
    staff = signed_in(world, "staff@example.com", portal=True)
    listing = f"{PORTAL}/customers"
    params = {"q": "Sobie Test", "status": status, "page": "1"}
    page = staff.get(listing, params=params)
    response = post_from_page(
        staff, page, f"{PORTAL}/accounts/{key}/lock", source="customers", confirm="yes", **params,
    )
    assert response.status_code == 303

    after_lock = staff.get(response.headers["location"], follow_redirects=False)
    if status == "all":
        assert after_lock.context["selected_key"] == str(key)
    else:
        assert after_lock.status_code == 303
        destination = urlparse(after_lock.headers["location"])
        assert destination.path == f"{listing}/{key}"
        assert parse_qs(destination.query) == {name: [value] for name, value in (params | {"lock": "locked"}).items()}
        after_lock = staff.get(after_lock.headers["location"])
        assert after_lock.context["account"]["key"] == key
        assert after_lock.context["account"]["status"] == "LOCKED"
        filtered = staff.get(after_lock.context["list_url"])
        assert filtered.context["selected_key"] == str(other)
        assert "Đã khóa tài khoản." not in filtered.text

    assert after_lock.status_code == 200
    assert after_lock.text.count("Đã khóa tài khoản.") == 1


def test_uc08_ac10_lock_and_demotion_leave_an_active_admin(world):
    first = world.seed_member("one@example.com", role="admin", phone="0901000001")
    second = world.seed_member("two@example.com", role="admin", phone="0901000002")
    locker = signed_in(world, "one@example.com", portal=True)
    editor = signed_in(world, "two@example.com", portal=True)
    first_page = locker.get(f"/api/v1/identity/portal/accounts/{first}/edit")
    second_path = f"/api/v1/identity/portal/accounts/{second}/edit"
    second_page = editor.get(second_path)
    start = Barrier(2, timeout=10)

    def submit_lock():
        start.wait()
        path = f"/api/v1/identity/portal/accounts/{first}/lock"
        return post_from_page(locker, first_page, path, confirm="yes")

    def submit_demote():
        start.wait()
        return post_from_page(editor, second_page, second_path, role="employee")

    with ThreadPoolExecutor(max_workers=2) as workers:
        lock_response = workers.submit(submit_lock)
        demote_response = workers.submit(submit_demote)
        assert sorted((lock_response.result().status_code, demote_response.result().status_code)) == [303, 400]
    assert world.sql("""SELECT count(*) FROM identity.account JOIN identity.role
        ON account_role_key=role_key WHERE role_code='admin' AND account_status='ACTIVE'""")[0][0] == 1
