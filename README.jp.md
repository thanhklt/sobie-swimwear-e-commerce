# Sobie · 水着のオンラインストア V1

<p align="center">
  <a href="README.md">Tiếng Việt</a> | <a href="README.en.md">English</a> | <a href="README.jp.md">日本語</a>
</p>

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![HTMX](https://img.shields.io/badge/HTMX-3366CC)
![Jinja](https://img.shields.io/badge/Jinja-B41717)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)
![Redis](https://img.shields.io/badge/Redis-DC382D)

Sobie は、オンラインストアと店舗の業務システムをつなぎます。お客様は **Storefront** でデザインとサイズを選んで注文し、スタッフは **Portal** で注文、在庫、配送を管理します。

[画面紹介](#showcase) · [ローカル環境の構築](#start) · [システム構成](#architecture) · [ドキュメント](#docs)

## 目次

| 製品 | 設計 | 開発 |
|---|---|---|
| [1. 概要](#overview) | [4. 技術構成](#stack) | [8. ディレクトリ構成](#structure) |
| [2. 画面紹介](#showcase) | [5. システム構成](#architecture) | [9. ローカル環境の構築](#start) |
| [3. 機能](#features) | [6. データモデル](#data) | [10. テスト](#tests) |
| [12. ロードマップ](#roadmap) | [7. 実装上のポイント](#engineering) | [11. ドキュメント](#docs) |

<a id="overview"></a>
## 1. 概要

<p align="center">
  <img src="images/sobie_logo.webp" alt="Sobie のロゴ" width="240">
</p>

**Sobie** は水着とビーチ用品を扱うブランドです。オンラインストアの在庫は一つの倉庫で管理します。Storefront で注文が入ると、サイズ別の販売可能数が更新され、Portal に注文が表示されます。

<a id="showcase"></a>
## 2. 画面紹介

### Storefront · トップページ

[![検索欄、カテゴリ、商品一覧へのボタンがあるトップページ](images/storefront.png)](images/storefront.png)

### Portal · 売上ダッシュボード

[![売上高、売上総利益、注文状況、売れ筋商品をサンプルデータで表示したスタッフ画面](images/portal.png)](images/portal.png)

### Portal · 統計

[![収支、年別の利益比較、四半期ごとの商品別売上を表示する統計画面](images/portal-statistics.png)](images/portal-statistics.png)

<a id="features"></a>
## 3. 役割別の機能

機能分解図（BFD）では、サイトの機能を **8 つの業務領域** に分類しています。各列に、その領域で行う操作を示します。

[![アカウント管理からレポート作成、検索までの 8 領域を示す機能分解図](images/sobie_bfd.webp)](images/sobie_bfd.webp)

- **ゲスト**はカテゴリやコレクションを閲覧し、商品を検索・絞り込みできます。ログインすると、カートの内容がアカウントに同期されます。
- **会員**はプロフィールやお気に入りを管理し、サイズを選んでクーポンを適用できます。代金引換（COD）で注文し、受け取りまで配送状況を確認できます。
- **スタッフ**は商品、仕入先、入庫伝票、販促キャンペーンを管理します。Portal で注文を検索・確定し、配送業者への引き渡し、売上の確認、Excel レポートの出力を行います。
- **管理者**はアカウントの作成と管理を担当し、スタッフと管理者の間で権限を変更できます。

**配送シミュレーター**は集荷と配送結果の通知を再現します。配達が完了すると請求書の発行ジョブが登録され、配達に失敗すると注文した数量がサイズ別に在庫へ戻ります。

<a id="stack"></a>
## 4. 技術構成

| 項目 | 使用技術 |
|---|---|
| Web アプリケーション | Python 3.11+, FastAPI, Jinja2, Pydantic Settings |
| データアクセス | SQLModel, SQLAlchemy AsyncIO, asyncpg |
| データストア | PostgreSQL, Redis |
| 請求書・レポート出力 | fpdf2, openpyxl |
| 開発環境 | Poetry, Docker Compose |
| テスト | pytest, Playwright |

<a id="architecture"></a>
## 5. システム構成

### 5.1. 全体構成

Sobie は**モジュラーモノリス**を採用しています。Storefront と Portal は同じ FastAPI アプリケーションで動作し、PostgreSQL と Redis を共有します。モジュール間の連携には Python の関数呼び出しを使います。配送シミュレーターは別プロセスで動作し、HTTP で Sobie と通信します。

```mermaid
flowchart TB
    Customer[ゲスト・会員] --> Store
    Staff[スタッフ・管理者] --> Portal
    subgraph Sobie["Sobie · FastAPI"]
        Store["Storefront"] --> Routes
        Portal["Portal"] --> Routes
        Routes[ルーティングと権限チェック] --> Services
        Webhook[配送 Webhook] --> Services
        Jobs[バックグラウンドジョブ] --> Services
        Services[各モジュールのサービス] --> Repos[各モジュールのリポジトリ]
    end
    Repos --> PG[("PostgreSQL")]
    Repos --> Redis[("Redis")]
    Services -->|キャッシュ| Redis
    Services -->|ログイン| Google["Google OIDC"]
    Services -->|ワンタイムパスワード送信| Mail[SMTP サーバー]
    Services -->|商品画像の保存| R2["Cloudflare R2"]
    Services -->|注文の引き渡し| Carrier[配送シミュレーター]
    Carrier -->|配送状況の更新| Webhook
```

- **画面とアクセス制御** - FastAPI は Jinja2 で HTML を生成し、JSON エンドポイントも提供します。お客様は Storefront を利用します。Portal は社内機能へのアクセス時にスタッフまたは管理者の権限を確認します。
- **データ管理** - PostgreSQL にアカウント、商品、在庫、注文、取引の記録を保存します。Redis には登録時の一時的な認証データ、商品カタログのキャッシュ、売れ筋ランキングを保存します。
- **バックグラウンドジョブ** - [アプリケーションの起動処理](app/main.py)で未処理の請求書を発行するジョブを開始します。`TOP_SELLERS_JOB_ENABLED` が有効な場合は売れ筋ランキングの更新ジョブも開始します。どちらも FastAPI のプロセス内で動作します。

### 5.2. モジュールの責務と連携

[アプリケーションのエントリーポイント](app/main.py)で 9 モジュールのルーターを登録します。各モジュールは自身のデータへのアクセスを管理します。別のモジュールの機能が必要な場合、サービスはそのモジュールが `facade.py` で公開する関数を呼び出します。

矢印は呼び出し元から機能を提供するモジュールに向かいます。

```mermaid
flowchart LR
    identity -->|ワンタイムパスワード送信| notification
    identity -->|カートの初期化| shopping
    search --> identity
    search --> catalog
    search --> ordering
    reporting -->|売上データ| ordering
    reporting -->|商品情報| catalog
    ordering -->|カートの取得・更新| shopping
    ordering -->|割引の検証| promotion
    ordering -->|在庫のロック・引き当て| catalog
    ordering -->|在庫の戻し入れ依頼| inventory
    inventory -->|サイズ別在庫の更新| catalog
    ordering -->|注文の引き渡し| shipping
    shipping -->|配送結果| ordering
```

[残りの 2 モジュール](app/modules/)のうち、[notification](app/modules/notification/facade.py) は内部向けのメール送信機能を提供します。[payment](app/modules/payment/router.py) のルーターはひな形のみで、FastAPI には未登録です。現在、代金引換は `ordering` が処理します。

### 5.3. 注文処理の構成

[注文確定時](app/modules/ordering/services/checkout.py)に、`ordering` は `shopping` からカートを取得し、`catalog` でサイズ別の在庫をロックして減算し、`promotion` で割引を検証します。注文処理のトランザクションでは各モジュールが同じデータベースセッションを共有します。

```mermaid
flowchart TD
    Store[Storefront] --> Route
    subgraph Ordering
        Route[ルーター] --> Checkout[注文サービス]
        Checkout --> Orders[注文リポジトリ]
    end
    subgraph Catalog
        Facade[商品カタログの窓口] --> Stock[在庫サービス]
        Stock --> Items[商品バリエーションのリポジトリ]
    end
    Checkout --> Cart[カートの窓口]
    Checkout --> Facade
    Checkout --> Promo[販促機能の窓口]
    Orders --> DB[(PostgreSQL)]
    Items --> DB
```

ルーターは入力を検証します。サービスは業務処理を調整し、トランザクションを管理します。リポジトリは所属モジュールが所有するテーブルを読み書きします。

<a id="data"></a>
## 6. データモデル

[![Sobie のデータモデル](images/data_model.png)](images/data_model.png)

<a id="engineering"></a>
## 7. 実装上のポイント

### 7.1. 認証と認可

Storefront と Portal はどちらも**セッション認証**を採用しています。ログインが成功すると、サーバーはセッションを作成し、識別子を Cookie でブラウザーに送ります。以降のリクエストでは、この識別子でユーザーを特定してから権限を確認します。

- **アカウント認証** - メールで受け取ったワンタイムパスワード（OTP）で会員登録するか、Google でログインできます。パスワードを使う場合、[identity モジュール](app/modules/identity/repository/accounts.py)が PostgreSQL の `pgcrypto` で bcrypt ハッシュを生成・検証します。コスト係数は 10 です。
- **セッション管理** - Storefront は `storefront_session`、Portal は `portal_session` という別々の Cookie を使います。Cookie を受け取るたびに、[認証サービス](app/modules/identity/services/sessions.py)がサーバー側のセッションを確認し、有効なら期限を延長します。
- **ロールベースアクセス制御（RBAC）** - 各ルートは [`require_roles()`](app/security/session.py) でアクセスを許可するロールを指定します。[Portal](app/modules/identity/routers/portal_accounts.py) でアカウントを作成したりロールを変更したりできるのは管理者だけです。ログイン済みのスタッフが該当ルートに直接アクセスしても拒否されます。

### 7.2. 同時実行制御

- **悲観的ロック** - 同じサイズの最後の 1 点に注文が集中した場合、先行トランザクションは在庫確認の前に `FOR UPDATE` で対象行をロックします。後続のトランザクションはロックの解除を待ってから残数を確認します。

  在庫確認、割引の利用記録、在庫の減算、注文の作成を**一つのトランザクション**で行います。途中で失敗するとすべての変更を取り消します。[注文のキャンセル時](app/modules/ordering/services/cancellation.py)には、キャンセル処理と同じトランザクションで在庫を戻します。

  <details>
  <summary>注文処理の Python コード例を表示</summary>

  [checkout.py](app/modules/ordering/services/checkout.py) では各モジュールに同じ `db` セッションを渡します。以下では価格計算、`lines` の作成、注文作成時の引数を省略しています。

  ```python
  async with session_factory() as db, transaction(db):
      quantities = await shopping_facade.list_cart_variant_quantities(
          db, account_key, for_update=True
      )
      stock = await catalog_facade.lock_stock(db, quantities, mode="update")

      for variant_key, quantity in quantities.items():
          locked = stock.get(variant_key)
          if locked is None or quantity > locked["quantity"]:
              raise errors.InsufficientStockError("選択したサイズの在庫が不足しています。")

      # ... 価格を確認し、lines を作成して選択した割引を検証する。
      if selected_promotion_key:
          consumed = await promotion_facade.consume_promotion(db, selected_promotion_key)
          if not consumed:
              raise errors.DiscountChangedError("割引は無効になりました。")

      for line in lines:
          await catalog_facade.deduct_stock(db, line.variant_key, line.quantity)

      order = await order_repository.create_a_order(db, ...)  # 引数を省略
      # ... 注文明細とステータス履歴を保存し、購入した商品をカートから削除する。
  ```

  在庫を減らした後に注文の作成に失敗した場合、[transaction(db)](app/database/transaction.py) が在庫の減算と割引の利用記録を両方ロールバックします。成功した場合はすべての変更をまとめてコミットします。

  </details>

- **割引の再検証** - カートに表示された割引が注文前に利用上限に達することがあります。[注文確定時](app/modules/ordering/services/checkout.py)に価格、キャンペーン予算、残りの利用回数を再確認します。割引が無効になっていれば注文処理を中断し、変更後の合計金額をお客様に再確認してもらいます。

- **注文の状態遷移** - [配送結果を受信](app/modules/ordering/services/shipping_status.py)すると、注文をロックし、現在の状態が想定する遷移元と一致するか確認して二重処理を防ぎます。配達に失敗した場合は在庫を戻します。配達が完了した場合は、状態の更新、代金引換の入金記録、請求書発行ジョブの登録を同じトランザクションで行い、コミット後に請求書を発行します。

### 7.3. Redis によるキャッシュ

Storefront は Redis から 4 種類のデータを読み取ります。図に各キーの名前、最長有効期間（TTL）、保存内容を示します。

```mermaid
flowchart LR
    R[("Redis")] --> P["catalog:products"]
    R --> T["catalog:taxa"]
    R --> V["catalog:home_vouchers"]
    R --> S["reporting:top_sellers:week"]
    P -->|60 分| PD["商品名、画像、価格帯、割引率<br/>サイズと在庫の有無"]
    T -->|60 分| TD["カテゴリ、コレクション、性別、<br/>サイズ、ナビゲーションメニュー"]
    V -->|最長 60 分| VD["クーポンコード、割引率、<br/>最低注文金額"]
    S -->|30 分| SD["直近 7 日間の売れ筋上位 15 商品<br/>商品 ID と配達済み数量"]
```

- **Storefront のデータ** - キャッシュがない場合や Redis が応答しない場合、[catalog モジュール](app/modules/catalog/cache.py)は PostgreSQL からデータを取得します。[トップページのクーポン](app/modules/catalog/services/home.py)は、次の 60 分以内に有効期間の開始や終了を迎える場合、その時点まで TTL を短縮します。
- **注文後のキャッシュ無効化** - [注文処理](app/modules/ordering/services/checkout.py)ではトランザクション内で在庫と割引を確認します。特定のサイズが売り切れた場合やキャンペーン予算を消費した場合は、コミット後に商品一覧のキャッシュを削除します。クーポンが利用上限に達した場合やキャンペーン予算を使い切った場合は、トップページのクーポンキャッシュを削除します。
- **売れ筋ランキング** - `TOP_SELLERS_JOB_ENABLED` が有効な場合、[バックグラウンドジョブ](app/modules/reporting/jobs.py)がランキングを再計算して Redis に 30 分の有効期限で保存し、次の更新まで 10 分待機します。キャッシュがない場合、形式が不正な場合、または Redis の障害時には、[集計サービス](app/modules/reporting/services/top_sellers.py)が販売データから直接計算します。

[identity モジュール](app/modules/identity/repository/challenges.py)も Redis を使用し、登録の進行状況の保存、OTP の送信頻度の制限、IP アドレスごとのパスワード認証試行回数の集計を行います。

<a id="structure"></a>
## 8. ディレクトリ構成

```text
app/
├── main.py           # アプリの初期化、ルーターとジョブの登録
├── modules/          # 業務・通知モジュール
├── security/         # セキュリティ基盤
└── shared/           # 共通ユーティリティと UI 部品
infra/                # Docker Compose と PostgreSQL スクリプト
shipping_mock/        # 配送シミュレーター
specs/                # 要件、ユースケース、データモデル
docs/sequence/        # モジュール別シーケンス図
tests/                # モジュール別テスト
```

<a id="start"></a>
## 9. ローカル環境の構築

Python 3.11 以上、Poetry、Docker Compose が使える Docker 環境を用意し、プロジェクトのルートで PowerShell を開きます。

**手順 1. 依存パッケージのインストールと設定ファイルの作成**

```powershell
poetry install --no-root --with test
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

[設定例](.env.example)を参考に `.env` に必要な値を入力し、接続先が [Docker Compose](infra/docker-compose.yml) の設定と一致することを確認します。認証情報はローカル環境で管理してください。

**手順 2. PostgreSQL と Redis の起動**

```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis
docker compose -f infra/docker-compose.yml ps
```

PostgreSQL の初期化が完了するまで待ちます。空のデータベースを初期化するときにサンプルデータが読み込まれます。

**手順 3. アプリケーションの起動**

```powershell
poetry run uvicorn app.main:app --reload
```

[Storefront](http://127.0.0.1:8000/) を開き、[画面例](#showcase)と見比べてください。

配送をテストする場合は、[配送シミュレーター](shipping_mock/)用の Python 環境を別途用意します。`shipping_mock/` で `python -m pip install .` を実行してから `python -m shipping_mock` で起動します。Sobie とシミュレーターはルートの `.env` にある `SHIPPING_MOCK_TOKEN` を共有します。

<a id="tests"></a>
## 10. テスト

テストはモジュール別に整理されています。`test_ucXX_acN_...` という名前から、[ユースケース仕様](specs/use-cases/README.md)の該当する受け入れ基準を確認できます。

```powershell
# 注文モジュールのみテスト
poetry run pytest tests/ordering

# すべてのテストを実行
poetry run pytest
```

Playwright 用の Chromium が未導入の場合は、画面テストの前に `poetry run playwright install chromium` を実行します。

<a id="docs"></a>
## 11. ドキュメント

| 内容 | 参照先 |
|---|---|
| 業務要件 | [フェーズ 1 の範囲](specs/business-requirements/BR-GIAIDOAN1.md) |
| 業務フローと受け入れ基準 | [ユースケース一覧](specs/use-cases/README.md) |
| エンティティと関連 | [エンティティ図](specs/entity-model/entity_diagram_v2.md) |
| データモデルとサンプルデータ | [DBML](specs/entity-model/data_model_v2.dbml) · [PostgreSQL 初期化](infra/postgres/init.sql) · [初期データ](infra/postgres/seed.sql) |

<a id="roadmap"></a>
## 12. ロードマップ

[仕様書](specs/use-cases/README.md)では決済機能を 2 段階に分けています。

- **フェーズ 1** — [代金引換（COD）](specs/use-cases/ordering/UC-19-place-order-cod.md)
- **フェーズ 2** — [VietQR 決済](specs/use-cases/ordering/UC-20-place-order-qr.md)、[SePay による入金照合](specs/use-cases/payment/UC-25-confirm-bank-transfer.md)、[支払期限を過ぎた注文の自動キャンセル](specs/use-cases/ordering/UC-24-auto-cancel-overdue-qr-order.md)

[初期設定](app/config/settings.py)は `QR_PAYMENT_ENABLED=False` です。注文画面では QR 決済が無効な状態で表示され、代金引換のみ選択できます。
