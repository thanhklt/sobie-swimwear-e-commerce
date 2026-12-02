from datetime import date
import re

import pytest

from identity_support import login, post, post_from_page, profile, signed_in, submit


PROFILE_PATH = "/api/v1/identity/account/profile"


def stored_profile(world, key):
    row = world.sql(
        """SELECT account_id, account_name, account_date_of_birth, account_house_number,
                  account_ward, account_city, account_email, account_phone_number
           FROM identity.account WHERE account_key=$1""",
        key,
    )[0]
    return {column.removeprefix("account_"): value for column, value in row.items()}


# UC-04 AC-1: Cập nhật thành công
# UC-04 AC-2: Khách hàng không đổi được email
def test_uc04_ac1_ac2_profile_updates_keep_email(world):
    key = world.seed_member("old@example.com")
    before = stored_profile(world, key)
    client = signed_in(world, "old@example.com")
    edit_page = client.get(PROFILE_PATH, params={"edit": "1"})
    assert edit_page.status_code == 200
    assert "Chỉnh sửa thông tin" in edit_page.text
    email = re.search(r'<input id="email"[^>]*>', edit_page.text)
    assert email and 'value="old@example.com"' in email.group() and "readonly" in email.group()
    assert 'name="email"' not in edit_page.text
    edit_card = edit_page.text.split('class="profile-card"', 1)[1].split("</section>", 1)[0]
    assert set(re.findall(r'\sid="([^"]+)"', edit_card)) == {
        "profile-card-title", "name", "date_of_birth", "email", "phone_number",
        "house_number", "ward", "city",
    }
    for field in ("house_number", "ward", "city"):
        assert f'<label for="{field}">' in edit_page.text
        assert f'id="{field}" name="{field}"' in edit_page.text

    values = profile(date_of_birth="03/02/1990")
    response = post_from_page(client, edit_page, PROFILE_PATH, **values)
    assert response.status_code == 303
    assert response.headers["location"] == PROFILE_PATH + "?saved=1"
    page = client.get(response.headers["location"])
    assert page.status_code == 200
    assert "Thông tin cá nhân" in page.text
    assert 'role="status">Đã lưu thông tin tài khoản.</p>' in page.text
    assert values["name"] in page.text
    assert "03/02/1990" in page.text
    assert "091 234 5678" in page.text
    assert ", ".join(values[field] for field in ("house_number", "ward", "city")) in page.text
    email = re.search(r'<dd data-field="email">.*?</dd>', page.text, re.DOTALL)
    assert email and before["email"] in email.group() and "<input" not in email.group()
    assert 'name="email"' not in page.text
    view_card = page.text.split('class="profile-card"', 1)[1].split("</section>", 1)[0]
    assert set(re.findall(r'\sid="([^"]+)"', view_card)) == {"profile-card-title"}
    assert set(re.findall(r'\sdata-field="([^"]+)"', view_card)) == {
        "name", "date_of_birth", "email", "phone_number", "address",
    }
    assert stored_profile(world, key) == values | {
        "id": before["id"],
        "date_of_birth": date(1990, 2, 3),
        "email": before["email"],
    }
    assert not world.mail
    assert post(client, "/api/v1/identity/logout").status_code == 303
    for identifier in (before["email"], values["phone_number"]):
        assert login(world.new_client(), identifier).status_code == 303
    assert login(world.new_client(), values["email"]).status_code == 401


# UC-04 AC-3: Số điện thoại trùng tài khoản khác
# UC-04 AC-4: Dữ liệu không hợp lệ
@pytest.mark.parametrize("field,value,message", [
    ("phone_number", "0981234567", "Số điện thoại đã được sử dụng"),
    ("phone_number", "abc", "Số điện thoại không hợp lệ"),
    ("name", "", "Vui lòng nhập họ tên"),
])
def test_uc04_ac3_ac4_profile_error_preserves_existing_values(world, field, value, message):
    key = world.seed_member("old@example.com", phone="0901000001")
    world.seed_member("taken@example.com", phone="0981234567")
    before = stored_profile(world, key)
    client = signed_in(world, "old@example.com")
    values = profile(**{field: value})
    edit_page = client.get(PROFILE_PATH, params={"edit": "1"})
    response = post_from_page(client, edit_page, PROFILE_PATH, **values)
    assert response.status_code == 400
    assert "Chỉnh sửa thông tin" in response.text
    input_markup, separator, following_markup = response.text.partition(f'id="{field}"')
    assert input_markup and separator
    field_markup = following_markup.split("<label", 1)[0]
    assert f'value="{value}"' in field_markup.split(">", 1)[0]
    assert f'<p role="alert">{message}</p>' in field_markup
    assert stored_profile(world, key) == before


def test_uc04_ac5_admin_edits_selected_customer(world):
    key = world.seed_member("old@example.com")
    other_key = world.seed_member("other@example.com")
    world.seed_member("admin@example.com", role="admin", phone="0901000001")
    before = stored_profile(world, key)
    other_before = stored_profile(world, other_key)
    assert before["id"].startswith("KH-")
    admin = signed_in(world, "admin@example.com", portal=True)
    customer = signed_in(world, "old@example.com")
    updates = {"name": "Nguyễn Minh Anh", "house_number": "12 Nguyễn Huệ", "ward": "Sài Gòn", "city": "TP. Hồ Chí Minh"}
    response = submit(admin, f"/api/v1/identity/portal/accounts/{key}/edit", **updates)
    assert response.status_code == 303
    assert stored_profile(world, key) == before | updates
    assert stored_profile(world, other_key) == other_before
    page = customer.get(PROFILE_PATH)
    assert page.status_code == 200
    assert before["id"] in page.text
    assert updates["name"] in page.text
    assert ", ".join(updates[field] for field in ("house_number", "ward", "city")) in page.text


# UC-04 AC-6 / UC-19 AC-18: Bổ sung hồ sơ và điền dữ liệu nhận hàng từ checkout
def test_uc04_ac6_checkout_profile_returns_only_saved_shipping_fields(world):
    key = world.seed_member("customer@example.com")
    before = stored_profile(world, key)
    client = signed_in(world, "customer@example.com")
    headers = {"Origin": str(client.base_url).rstrip("/"), "Accept": "application/json"}
    path = PROFILE_PATH + "?checkout=1"

    incomplete = post(client, path, headers=headers, **profile(date_of_birth=""))
    assert incomplete.status_code == 400
    assert incomplete.json()["field"] == "date_of_birth"
    assert stored_profile(world, key) == before

    values = profile()
    saved = post(client, path, headers=headers, **values)
    assert saved.status_code == 200
    assert saved.json() == {
        "name": values["name"], "phone": values["phone_number"],
        "house_number": values["house_number"], "ward": values["ward"], "city": values["city"],
    }
    assert stored_profile(world, key) == values | {
        "id": before["id"],
        "date_of_birth": date(1995, 1, 1),
        "email": before["email"],
    }
