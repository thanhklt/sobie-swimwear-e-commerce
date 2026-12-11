from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

import pytest

from identity_support import post_from_page, profile, signed_in, submit


def seed_admin(world, n=1):
    email = f"admin{n}@example.com"
    key = world.seed_member(email, role="admin", phone=f"090100000{n}")
    return key, email


def test_uc07_ac1_account_list_paginates_25_accounts(world):
    _, email = seed_admin(world)
    for n in range(24):
        world.seed_member(f"customer{n:02}@example.com", phone=f"09023456{n:02}")
    admin = signed_in(world, email, portal=True)
    first = admin.get("/api/v1/identity/portal/accounts")
    second = admin.get("/api/v1/identity/portal/accounts?page=2")
    assert first.status_code == second.status_code == 200
    assert first.headers["cache-control"] == second.headers["cache-control"] == "no-store"
    assert first.text.count("data-account-row") == 20 and second.text.count("data-account-row") == 5
    assert "Trang sau" in first.text and "Trang trước" in second.text
    assert "customer00@example.com" in first.text and "customer00@example.com" not in second.text
    assert "customer23@example.com" in second.text and "customer23@example.com" not in first.text
    assert email in first.text
    assert "group=all&amp;q=&amp;page=2" in first.text


@pytest.mark.parametrize("search", ["Sobie Test", "contact", "0981234567"])
def test_uc07_ac2_ac3_list_search(world, search):
    _, email = seed_admin(world)
    _, other_admin_email = seed_admin(world, 2)
    world.seed_member("contact@example.com", phone="0981234567")
    world.seed_member("staff@example.com", role="employee", phone="0987654321")
    admin = signed_in(world, email, portal=True)
    path = "/api/v1/identity/portal/accounts"
    index = admin.get(path, params={"group": "customers"})
    assert index.headers["cache-control"] == "no-store"
    assert all(text in index.text for text in ("contact@example.com", "0981234567", "Khách hàng", "Hoạt động"))
    table = index.text.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "contact@example.com" in table
    assert "staff@example.com" not in table and email not in table and other_admin_email not in table
    all_accounts = admin.get(path)
    assert all(email in all_accounts.text for email in ("contact@example.com", "staff@example.com", other_admin_email))
    assert "contact@example.com" in admin.get(path, params={"q": search}).text
    employees = admin.get(path, params={"group": "employees"})
    assert "staff@example.com" in employees.text and "contact@example.com" not in employees.text
    assert email in employees.text and other_admin_email in employees.text
    assert '<th scope="col">Vai trò</th>' in employees.text
    found_admin = admin.get(path, params={"group": "employees", "q": other_admin_email})
    assert other_admin_email in found_admin.text and "staff@example.com" not in found_admin.text
    assert found_admin.text.count("data-account-row") == 1
    assert "contact@example.com" in admin.get(path, params={"group": "customers", "q": search}).text
    assert "Không tìm thấy tài khoản" in admin.get(path, params={"group": "customers", "q": "no-match"}).text
    assert "contact@example.com" not in admin.get(path, params={"group": "employees", "q": "contact"}).text


def test_uc07_ac4_ac6_edit_fields_and_reject_duplicate(world):
    _, email = seed_admin(world)
    key = world.seed_member("contact@example.com", role="employee", phone="0981234567")
    world.seed_member("duplicate@example.com", role="employee", phone="0981234568")
    admin = signed_in(world, email, portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    saved = submit(admin, path, **profile(role="employee"))
    assert saved.status_code == 303
    saved_path = saved.headers["location"]
    assert saved_path == path + "?saved=1"
    page = admin.get(saved_path)
    assert "Nguyễn Minh Anh" in page.text and "Đã lưu thông tin tài khoản" in page.text

    rejected = post_from_page(admin, page, saved_path, **profile(email="duplicate@example.com", role="admin"))
    assert rejected.status_code == 400 and "Email đã được sử dụng" in rejected.text
    unchanged = world.sql("""SELECT account_email, role_code FROM identity.account
        JOIN identity.role ON account_role_key=role_key WHERE account_key=$1""", key)
    assert tuple(unchanged[0]) == ("new@example.com", "employee")
    assert "Đã lưu thông tin tài khoản" not in rejected.text


def test_uc07_ac5_ac10_promotion_renumbers_and_revokes(world):
    _, email = seed_admin(world)
    key = world.seed_member("staff@example.com", role="employee", phone="0981234567")
    staff = signed_in(world, "staff@example.com", portal=True)
    admin = signed_in(world, email, portal=True)
    response = submit(admin, f"/api/v1/identity/portal/accounts/{key}/edit", role="admin")
    assert response.status_code == 303
    assert staff.get("/api/v1/identity/portal/customers", follow_redirects=False).headers["location"] == "/api/v1/identity/portal/login"
    rows = world.sql("""SELECT account_id, role_code, account_email, account_phone_number,
          crypt('123456', account_hash_password) = account_hash_password
          FROM identity.account JOIN identity.role ON account_role_key=role_key WHERE account_key=$1""", key)
    assert rows[0][0].startswith("AD-SOBIETEST-19950101-")
    assert tuple(rows[0])[1:] == ("admin", "staff@example.com", "0981234567", True)


def test_uc07_ac4_ac5_ac10_profile_and_role_save_together(world):
    _, email = seed_admin(world)
    key = world.seed_member("staff@example.com", role="employee", phone="0981234567")
    staff = signed_in(world, "staff@example.com", portal=True)
    admin = signed_in(world, email, portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    page = admin.get(path)
    edit_form = page.text.split('<form method="post" class="identity-form">', 1)[1].split("</form>", 1)[0]
    assert 'name="name"' in edit_form and 'name="role"' in edit_form and ">Lưu</button>" in edit_form
    response = post_from_page(admin, page, path, **profile(role="admin", date_of_birth="1999-01-05"))
    assert response.status_code == 303
    rows = world.sql("""SELECT account_id, role_code, account_name, account_email, account_phone_number
        FROM identity.account JOIN identity.role ON account_role_key=role_key WHERE account_key=$1""", key)
    assert rows[0][0].startswith("AD-NGUYENMINHANH-19990105-")
    assert tuple(rows[0])[1:] == ("admin", "Nguyễn Minh Anh", "new@example.com", "0912345678")
    assert staff.get("/api/v1/identity/portal", follow_redirects=False).headers["location"] == "/api/v1/identity/portal/login"


@pytest.mark.parametrize("before,after", [("customer", "admin"), ("employee", "customer"), ("admin", "customer")])
def test_uc07_ac7_ac8_no_transition_between_customer_and_staff(world, before, after):
    _, email = seed_admin(world)
    key = world.seed_member("target@example.com", role=before, phone="0981234567")
    admin = signed_in(world, email, portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    if before == "customer":
        assert 'name="role"' not in admin.get(path).text
    assert submit(admin, path, role=after).status_code == 400
    assert world.sql("""SELECT role_code FROM identity.account JOIN identity.role
                        ON account_role_key=role_key WHERE account_key=$1""", key)[0][0] == before


def test_uc07_ac9_ac14_ac15_employee_customer_access_only(world):
    admin_key, _ = seed_admin(world)
    staff_key = world.seed_member("staff@example.com", role="employee", phone="0981234567")
    customer_key = world.seed_member("customer@example.com")
    staff = signed_in(world, "staff@example.com", portal=True)
    page = staff.get("/api/v1/identity/portal/customers")
    assert "customer@example.com" in page.text and "admin1@example.com" not in page.text
    assert staff.get(f"/api/v1/identity/portal/customers/{customer_key}").status_code == 200
    assert staff.get("/api/v1/identity/portal/accounts").status_code == 403
    assert staff.get(f"/api/v1/identity/portal/customers/{admin_key}").status_code == 404
    assert staff.get(f"/api/v1/identity/portal/customers/{staff_key}").status_code == 404
    form_page = staff.get("/api/v1/identity/portal/password")
    edit_path = f"/api/v1/identity/portal/accounts/{customer_key}/edit"
    assert post_from_page(staff, form_page, edit_path, **profile()).status_code == 403


def test_uc07_ac11_ac13_self_demotion_requires_another_admin(world):
    key, email = seed_admin(world)
    admin = signed_in(world, email, portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    assert submit(admin, path, role="employee").status_code == 400
    assert admin.get(path).status_code == 200
    seed_admin(world, 2)
    response = submit(admin, path, role="employee")
    assert response.status_code == 303 and response.headers["location"] == "/api/v1/identity/portal/login?role_changed=1"
    assert not admin.cookies.get("portal_session")


def test_uc07_ac12_failure_keeps_existing_role_code_and_sessions(world):
    _, email = seed_admin(world)
    key = world.seed_member("staff@example.com", role="employee", phone="0981234567")
    staff = signed_in(world, "staff@example.com", portal=True)
    admin = signed_in(world, email, portal=True, client=world.client_without_server_exceptions())
    query = """SELECT account_id, account_role_key, account_name, account_email, account_phone_number,
               account_date_of_birth, account_house_number, account_ward, account_city
        FROM identity.account WHERE account_key=$1"""
    counter_query = "SELECT last_number FROM identity.account_id_counter WHERE account_prefix='AD'"
    before = world.sql(query, key)
    counter_before = world.sql(counter_query)
    with world.fail_at("save_account"):
        response = submit(admin, f"/api/v1/identity/portal/accounts/{key}/edit", **profile(role="admin"))
    assert response.status_code == 500
    assert world.sql(query, key) == before
    assert world.sql(counter_query) == counter_before
    assert staff.get("/api/v1/identity/portal/customers").status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-store"
    assert "Cập nhật không thành công." in response.text


def test_uc07_ac17_employee_edits_customer_profile_and_preserves_email(world):
    world.seed_member("staff@example.com", role="employee", phone="0901000001")
    key = world.seed_member("customer@example.com", phone="0901000002")
    staff = signed_in(world, "staff@example.com", portal=True)
    customer = signed_in(world, "customer@example.com")
    path = f"/api/v1/identity/portal/customers/{key}/edit"
    page = staff.get(path)
    assert page.status_code == 200
    assert '<input id="email" value="customer@example.com" type="email" readonly>' in page.text
    query = """SELECT account_name, account_date_of_birth, account_house_number, account_ward,
                      account_city, account_phone_number, account_email, account_id, account_role_key,
                      account_hash_password
               FROM identity.account WHERE account_key = $1"""
    before = world.sql(query, key)[0]
    data = profile(date_of_birth="1997-02-03")
    del data["email"]
    response = post_from_page(staff, page, path, **data)
    assert response.status_code == 303
    assert "Đã lưu thông tin khách hàng." in staff.get(response.headers["location"]).text
    after = world.sql(query, key)[0]
    assert tuple(after[:6]) == (
        data["name"], date(1997, 2, 3), data["house_number"], data["ward"], data["city"], data["phone_number"],
    )
    assert after[6:] == before[6:]
    assert customer.get("/api/v1/identity/account/profile").status_code == 200


@pytest.mark.parametrize(("search", "new_name", "stays_listed"), [
    ("Sobie Test", "Sobie Test Cập Nhật", True),
    ("Sobie Test", "Nguyễn Minh Anh", False),
    ("Khách Cần Sửa", "Nguyễn Minh Anh", False),
])
def test_uc07_ac17_employee_sees_updated_customer_after_edit_from_list(world, search, new_name, stays_listed):
    world.seed_member("staff@example.com", role="employee", phone="0901000001")
    world.seed_member("other@example.com", phone="0901000002")
    key = world.seed_member("customer@example.com", phone="0901000003")
    if search == "Khách Cần Sửa":
        world.sql("UPDATE identity.account SET account_name=$1 WHERE account_key=$2", search, key, fetch=False)
    staff = signed_in(world, "staff@example.com", portal=True)
    listing = "/api/v1/identity/portal/customers"
    detail = f"{listing}/{key}"
    params = {"q": search, "status": "active", "page": "1"}
    page = staff.get(listing, params=params)
    response = post_from_page(staff, page, f"{detail}/edit", source="customers", name=new_name, **params)
    assert response.status_code == 303

    after_save = staff.get(response.headers["location"], follow_redirects=False)
    if stays_listed:
        assert after_save.context["selected_key"] == str(key)
    else:
        assert after_save.status_code == 303
        destination = urlparse(after_save.headers["location"])
        assert destination.path == detail
        assert parse_qs(destination.query) == {name: [value] for name, value in (params | {"saved": "1"}).items()}
        after_save = staff.get(after_save.headers["location"])
        assert after_save.context["account"]["key"] == key
        return_url = urlparse(after_save.context["list_url"])
        assert return_url.path == listing
        assert parse_qs(return_url.query) == {name: [value] for name, value in params.items()}

    assert after_save.status_code == 200
    assert new_name in after_save.text
    assert after_save.text.count("Đã lưu thông tin khách hàng.") == 1


@pytest.mark.parametrize(("fields", "expected"), [
    ({"email": "attempted@example.com"}, 403),
    ({"role": "customer"}, 403),
    ({"phone_number": "0901000003"}, 400),
])
def test_uc07_ac18_ac19_employee_rejected_edit_keeps_customer_profile(world, fields, expected):
    world.seed_member("staff@example.com", role="employee", phone="0901000001")
    key = world.seed_member("customer@example.com", phone="0901000002")
    world.seed_member("other@example.com", phone="0901000003")
    staff = signed_in(world, "staff@example.com", portal=True)
    path = f"/api/v1/identity/portal/customers/{key}/edit"
    query = """SELECT account_name, account_email, account_phone_number FROM identity.account WHERE account_key = $1"""
    before = world.sql(query, key)
    response = post_from_page(staff, staff.get(path), path, name="Attempted update", **fields)
    assert response.status_code == expected
    assert world.sql(query, key) == before
    if expected == 400:
        assert "Số điện thoại đã được sử dụng" in response.text
        assert 'type="email" readonly' in response.text


def test_uc07_ac18_employee_edit_from_list_retains_invalid_values_for_correct_customer(world):
    world.seed_member("staff@example.com", role="employee", phone="0901000001")
    world.seed_member("other@example.com", phone="0901000002")
    key = world.seed_member("customer@example.com", phone="0901000003")
    staff = signed_in(world, "staff@example.com", portal=True)
    listing = "/api/v1/identity/portal/customers"
    params = {"q": "Sobie Test", "status": "active", "page": "1"}
    page = staff.get(listing, params=params)
    response = post_from_page(
        staff, page, f"{listing}/{key}/edit",
        source="customers", name="Tên đang nhập", phone_number="0901000002", **params,
    )

    assert response.status_code == 400
    assert response.context["selected_key"] == response.context["edit_account_key"] == str(key)
    assert response.context["edit_error"].field == "phone_number"
    assert 'value="Tên đang nhập"' in response.text
    assert 'value="0901000002"' in response.text
    assert "Số điện thoại đã được sử dụng" in response.text
    assert world.sql("SELECT account_name, account_phone_number FROM identity.account WHERE account_key=$1", key)[0][:] == (
        "Sobie Test", "0901000003",
    )


def test_uc07_ac15_ac16_ac20_employee_directory_shows_complete_read_only_profile(world):
    admin_key, admin_email = seed_admin(world)
    world.seed_member("staff@example.com", role="employee", phone="0981234567")
    key = world.seed_member("colleague@example.com", role="employee", phone="0909999999")
    customer_key = world.seed_member("customer@example.com")
    world.sql("""
        UPDATE identity.account
        SET account_house_number='42', account_ward='Phường Bến Nghé', account_city='Thành phố Hồ Chí Minh'
        WHERE account_key=$1
    """, key, fetch=False)
    staff = signed_in(world, "staff@example.com", portal=True)
    prefix = "/api/v1/identity/portal"
    directory = staff.get(f"{prefix}/employees")
    assert directory.status_code == 200
    customers = staff.get(f"{prefix}/customers")
    assert customers.status_code == 200
    for page in (directory, customers):
        assert f'href="{prefix}/customers"' in page.text
        assert f'href="{prefix}/employees"' in page.text
        assert f'href="{prefix}/accounts/new"' not in page.text
    assert all(email in directory.text for email in ("staff@example.com", "colleague@example.com"))
    assert all(email not in directory.text for email in (admin_email, "customer@example.com"))
    assert "1995-01-01" in directory.text
    assert "42, Phường Bến Nghé, Thành phố Hồ Chí Minh" in directory.text
    assert "colleague@example.com" in staff.get(f"{prefix}/employees?q=0909999999").text
    detail = staff.get(f"{prefix}/employees/{key}")
    assert detail.status_code == 200
    code = world.sql("SELECT account_id FROM identity.account WHERE account_key=$1", key)[0][0]
    for value in (code, "Sobie Test", "1995-01-01", "42", "Phường Bến Nghé", "Thành phố Hồ Chí Minh",
                  "colleague@example.com", "0909999999", "Nhân viên", "Hoạt động"):
        assert value in detail.text
    assert f"{prefix}/accounts/{key}/lock" not in detail.text
    assert staff.get(f"{prefix}/employees/{admin_key}").status_code == 404
    assert staff.get(f"{prefix}/employees/{customer_key}").status_code == 404
    assert staff.get(f"{prefix}/customers/{key}/edit").status_code == 404
    admin = signed_in(world, admin_email, portal=True)
    assert admin.get(f"{prefix}/employees").status_code == 403
    assert admin.get(f"{prefix}/customers").status_code == 403
    assert admin.get(f"{prefix}/accounts").status_code == 200


def test_uc07_ac4_admin_can_still_change_customer_email(world):
    _, admin_email = seed_admin(world)
    key = world.seed_member("customer@example.com")
    admin = signed_in(world, admin_email, portal=True)
    path = f"/api/v1/identity/portal/accounts/{key}/edit"
    response = submit(admin, path, email="updated-customer@example.com")
    assert response.status_code == 303
    assert world.sql("SELECT account_email FROM identity.account WHERE account_key=$1", key)[0][0] == "updated-customer@example.com"


class _Inputs(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.by_id = {}
        self.all = []
        self.email_elements = []
        self._email_depth = 0
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "account-email":
            self.email_elements.append({"tag": tag, "text": ""})
            self._email_depth = 1
        elif self._email_depth and tag not in ("input", "br", "img", "hr"):
            self._email_depth += 1
        if tag == "input":
            self.all.append(attrs)
            if "id" in attrs:
                self.by_id[attrs["id"]] = attrs

    def handle_data(self, data):
        if self._email_depth:
            self.email_elements[-1]["text"] += data

    def handle_endtag(self, tag):
        if self._email_depth:
            self._email_depth -= 1


def _portal_profile(world, key):
    return dict(world.sql("""SELECT account_name, account_date_of_birth, account_phone_number,
        account_house_number, account_ward, account_city, account_email, account_id,
        account_role_key, account_hash_password, account_status
        FROM identity.account WHERE account_key=$1""", key)[0])


def _assert_own_profile_saved(world, role):
    key = world.seed_member("self@example.com", role=role, phone="0901000001")
    client = signed_in(world, "self@example.com", portal=True)
    path = "/api/v1/identity/portal/account"
    before = _portal_profile(world, key)
    token = client.cookies["portal_session"]
    sessions = world.sql("SELECT * FROM identity.session WHERE session_account_key=$1", key)
    data = profile(date_of_birth="1996-02-03")
    del data["email"]
    response = submit(client, path, **data)
    assert response.status_code == 303
    assert response.headers["location"] == path + "?saved=1"
    page = client.get(response.headers["location"])
    assert page.status_code == 200
    assert '<p class="notice success" role="status">Đã lưu thông tin tài khoản.</p>' in page.text
    expected = before | {f"account_{field}": value for field, value in data.items()}
    expected["account_date_of_birth"] = date(1996, 2, 3)
    assert _portal_profile(world, key) == expected
    assert client.cookies["portal_session"] == token
    assert world.sql("SELECT * FROM identity.session WHERE session_account_key=$1", key) == sessions
    assert client.get(path).status_code == 200


# UC-07 AC-21: Nhân viên tự sửa hồ sơ của mình
def test_uc07_ac21_employee_updates_own_profile(world):
    _assert_own_profile_saved(world, "employee")


# UC-07 AC-22: Admin tự sửa hồ sơ của mình
def test_uc07_ac22_admin_updates_own_profile(world):
    _assert_own_profile_saved(world, "admin")


@pytest.mark.parametrize("role", ["employee", "admin"])
# UC-07 AC-23: Email chỉ xem khi tự sửa hồ sơ
def test_uc07_ac23_own_profile_email_readonly(world, role):
    key = world.seed_member("self@example.com", role=role, phone="0901000001")
    client = signed_in(world, "self@example.com", portal=True)
    path = "/api/v1/identity/portal/account"
    page = client.get(path)
    assert page.status_code == 200
    inputs = _Inputs(page.text)
    assert not [attrs for attrs in inputs.all if attrs.get("name") == "email" or attrs.get("type") == "email"]
    assert "email" not in inputs.by_id
    assert len(inputs.email_elements) == 1
    assert inputs.email_elements[0]["tag"] != "input"
    assert inputs.email_elements[0]["text"].strip() == "self@example.com"
    response = post_from_page(client, page, path, **profile(email="different@example.com"))
    assert response.status_code == 303
    assert world.sql("SELECT account_email FROM identity.account WHERE account_key=$1", key)[0][0] == "self@example.com"


@pytest.mark.parametrize("role", ["employee", "admin"])
# UC-07 AC-24: Kiểm tra dữ liệu khi tự sửa hồ sơ
def test_uc07_ac24_own_profile_validation_and_duplicate_phone(world, role):
    key = world.seed_member("self@example.com", role=role, phone="0901000001")
    world.seed_member("other@example.com", phone="0901000002")
    client = signed_in(world, "self@example.com", portal=True)
    path = "/api/v1/identity/portal/account"
    before = _portal_profile(world, key)
    for field, value, message in (
        ("name", "", "Vui lòng nhập họ tên"),
        ("date_of_birth", "", "Vui lòng nhập ngày sinh"),
        ("date_of_birth", "1995-02-30", "Ngày sinh không hợp lệ"),
        ("phone_number", "invalid", "Số điện thoại không hợp lệ"),
        ("phone_number", "0901000002", "Số điện thoại đã được sử dụng"),
    ):
        data = profile(**{field: value})
        del data["email"]
        response = submit(client, path, **data)
        assert response.status_code == 400
        inputs = _Inputs(response.text).by_id
        assert inputs[field]["aria-invalid"] == "true"
        assert inputs[field]["aria-describedby"] == f"{field}-error"
        assert f'<p id="{field}-error" role="alert">{message}</p>' in response.text
        assert {name: inputs[name]["value"] for name in data} == data
        assert _portal_profile(world, key) == before


# UC-07 AC-25: Chỉ sửa được hồ sơ của chính mình
def test_uc07_ac25_own_profile_only_self(world):
    key = world.seed_member("self@example.com", role="employee", phone="0901000001")
    other = world.seed_member("other@example.com", role="admin", phone="0901000002")
    world.seed_member("customer@example.com", phone="0901000003")
    staff = signed_in(world, "self@example.com", portal=True)
    customer = signed_in(world, "customer@example.com")
    path = "/api/v1/identity/portal/account"
    own_before = _portal_profile(world, key)
    other_before = _portal_profile(world, other)
    data = profile()
    del data["email"]
    response = submit(staff, path, **data, account_key=str(other), role="admin")
    assert response.status_code == 303
    expected = own_before | {f"account_{field}": value for field, value in data.items()}
    expected["account_date_of_birth"] = date(1995, 1, 1)
    assert _portal_profile(world, key) == expected
    assert _portal_profile(world, other) == other_before
    for client in (customer, world.new_client()):
        for response in (
            client.get(path, headers={"HX-Request": "true"}, follow_redirects=False),
            client.post(path, data=data, headers={"Origin": "https://testserver", "HX-Request": "true"},
                        follow_redirects=False),
        ):
            assert response.status_code == 401
            assert response.headers["HX-Redirect"] == "/api/v1/identity/portal/login"
        browser_response = client.get(path, headers={"Accept": "text/html"}, follow_redirects=False)
        assert browser_response.status_code == 303
        assert browser_response.headers["location"] == "/api/v1/identity/portal/login"
    assert _portal_profile(world, key) == expected
    assert _portal_profile(world, other) == other_before
