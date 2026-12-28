# 反省
これはMediatorになっていない。もっとMediatorに集約する必要がある。
Runner同士がお互いを知らない状態を作る必要がある


# 注文処理システム

注文処理システムをイベント駆動で実装してみる。

## 環境変数の置き場所

- `.env`: DB・RabbitMQ の接続先、RabbitMQ の認証情報、Exchange・Queue・Routing Key の名前など、サービス間で共有する設定を置く。
- `api/.env`: API 専用の DB 認証情報を置く。
- `order/.env`: Order ワーカー専用の DB 認証情報を置く。
- `inventory/.env`: Inventory ワーカー専用の DB 認証情報を置く。
- `docker-compose.yaml`: 各サービスに共通の `.env` と必要な専用 `.env` を読み込み、公開ポートと起動順序を設定する。`MYSQL_ROOT_PASSWORD` も Compose の変数展開で指定できる。

API、Order、Inventory は共通の `.env` と各サービスの `.env` をこの順に読み込む。Mediator は共通の `.env` のみを使う。Compose はルートの `.env` を `${...}` の展開にも使うが、コンテナへ渡すには `env_file` の指定が必要。
Compose は RabbitMQ と MySQL の healthcheck 完了後に依存サービスを起動する。

RabbitMQ の接続、publish、consume は `mq_lib` を使う。API は broker の送信確認後に
202 を返し、Mediator と Order は次のキューへの送信確認後に受信メッセージを ack する。
キュー名と Routing Key を環境変数で指定しない場合は `order_system.*` を使う。

## 機能要件
- 発注
  新規オーダーを発行できる
- 発注ステータス閲覧
  現在のオーダーのステータスを確認できる(支払い待ち、発送まち、発送済み)
- 支払い
  発注済みのオーダーの支払いをする。

## 非機能要件
- 非同期処理をすること


# アーキテクチャ

## 責務
![alt text](responsibility.excalidraw.svg)


## 構成
![alt text](archi.excalidraw.svg)

### API
エントリーポイントとしてのAPI
Orderの作成、取得などの操作のエントリーポイント

1. **products一覧**
   - METHOD: GET
   - PATH: /products
   - BODY: None
   - RESPONSES:
     - 200: SUCCESS
       ```
       {
           metadata: {
               "productsCount": int,
           }
           products: [
               {
                   "productId": str,
                   "productName": str,
                   "amount": int
               },
           ]
       }
       ```
     - 500: INTERNAL SERVER ERROR

2. Order作成
  - METHOD: `POST`
  - PATH: `/orders`
  - BODY:
    ```
    {
        items: [
            {
                "productId": str,
                "quantity": int
            }
        ]
    }
    ```
  - RESPONSES:
    - 202: ACCEPTED
        ```
        {
            "orderId": str
        }
        ```
    - 500: INTERNAL SERVER ERROR

3. Order一覧
   - METHOD: `GET`
   - PATH: `/orders`
   - BODY: NONE
   - RESPONSES:
     - 200: SUCCESS
       ```
       {
            metadata: {
                "orderCount": int,
            },
            orders: [
                {
                    orderId: str,
                    total: int,
                    orderedDate: Date,
                    status: "PENDING" | "AWAITING_PAYMENT" | "PROCESSING_PAYMENT"|"PREPARING_SHIPMENT"|"SHIPPED"|"ERROR",
                },
            ]
       }
       ```
     - INTERNAL SERVER ERROR

4. 支払い
    - METHOD: `POST`
    - PATH: `/orders/{orderId}/payment`
    - BODY: None
    - RESPONSE:
      - 202: ACCEPTED
      - 500: INTERNAL SERVER ERROR


# Database

## テーブル一覧
### orders

|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|id|varchar(36)|True|-|False|False|
|ordered_date|date|False|-|False|False|
|status|enum("PENDING","AWAITING_PAYMENT","PROCESSING_PAYMENT","PREPARING_SHIPMENT","SHIPPED","ERROR")|False|-|False|False|

### order_items

|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|order_id|varchar(36)|True|orders.id|False|False|
|product_id|varchar(36)|True|-|False|False|
|count|int|False|-|False|False|
|price|int|False|-|False|False|

### products

|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|id|varchar(36)|True|-|False|False|
|name|varchar(255)|False|-|False|False|
|amount|int|False|-|False|False|

### payments

|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|payment_id|varchar(36)|True|-|False|False|
|order_id|varchar(36)|False|orders.id|True|False|
|paid_date|date|False|-|False|True|

### ships

|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|ship_id|varchar(36)|True|-|False|False|
|order_id|varchar(36)|False|orders.id|True|False|
|shipped_date|date|False|-|False|True|

### inventories

|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|product_id|varchar(36)|True|products.id|False|False|
|stock_count|int|False|-|False|False|

### order_operation_history
|カラム|データ型|PK|FK|UK|NULL|
|---|---|---|---|---|---|
|operation_id|varchar(36)|True|products.id|False|False|
|order_id|varchar(36)|False|order.id|False|False|
|operation|varchar(255)|False|-|False|False|
