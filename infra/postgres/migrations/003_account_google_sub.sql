-- Bổ sung cột Google OAuth cho identity.account (lệch DB volume cũ so với init.sql).
-- Chạy:
--   docker exec -i postgres psql -U sobie -d sobieDB -v ON_ERROR_STOP=1 < infra/postgres/migrations/003_account_google_sub.sql

ALTER TABLE identity.account
  ADD COLUMN IF NOT EXISTS account_google_sub varchar(255);

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'account_account_google_sub_key'
  ) THEN
    ALTER TABLE identity.account
      ADD CONSTRAINT account_account_google_sub_key UNIQUE (account_google_sub);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'account_login_method_ck'
  ) THEN
    ALTER TABLE identity.account
      ADD CONSTRAINT account_login_method_ck CHECK (
        account_hash_password IS NOT NULL OR account_google_sub IS NOT NULL
      );
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'account_google_customer_ck'
  ) THEN
    ALTER TABLE identity.account
      ADD CONSTRAINT account_google_customer_ck CHECK (
        account_google_sub IS NULL
        OR (account_id LIKE 'KH-%' AND btrim(account_google_sub) <> '')
      );
  END IF;
END
$$;
