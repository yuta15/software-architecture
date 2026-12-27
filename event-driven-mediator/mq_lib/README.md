# mq_lib の使い方

RabbitMQ への接続、送信確認付きの publish、手動 ack / nack の consume を行う。
利用側は Pika の Channel を直接操作しない。

## 1. 接続とキューの準備

```python
from mq_lib import ConnectionManager, declare_direct_queue

manager = ConnectionManager("localhost", 5672, "app", "password")
channel = manager.generate_channel()

declare_direct_queue(
    channel,
    exchange="events",
    queue="orders",
    routing_key="orders.create",
)
```

`generate_channel()` は呼ぶたびに新しい `MQChannel` を返す。同じ Channel を複数の Publisher / Consumer に渡して共有できる。Exchange・Queue・Binding を別の場所で作成済みなら、`declare_direct_queue()` は不要。Queue だけ宣言する場合は `declare_queue(channel, "orders")` を使う。

## 2. publish

```python
from pika import BasicProperties
from mq_lib import Publisher

publisher = Publisher(channel, exchange="events", routing_key="orders.create")
result = publisher.publish(
    b'{"order_id":"123"}',
    properties=BasicProperties(
        content_type="application/json",
        correlation_id="operation-123",
    ),
)

if result.confirmed:
    print("broker が受け付け、キューへルーティングされた")
else:
    print(result.status.value, result.error)
```

`Publisher` は Exchange と Routing Key の組ごとに作り、同じ配送先への送信では再利用する。`publish()` は確認を同期的に待ち、`PublishResult` を返す。`result.confirmed` は `result.status is PublishStatus.CONFIRMED` と同じ判定。失敗理由を区別するときは `result.status` を見る。`result.channel` には渡した `MQChannel` が入る。`CONFIRMED` は受信側の処理完了までは意味しない。

| `result.status` | 意味 |
| --- | --- |
| `CONFIRMED` | broker が受け付け、キューへルーティングされた |
| `UNROUTABLE` | 指定した Exchange と Routing Key でキューへ配送できない |
| `NACKED` | broker が送信を拒否した |
| `TIMEOUT` | 期限内に確認できず、送信されたか不明 |
| `ERROR` | 送信操作でエラーが発生。詳細は `result.error` |

送信確認の待機は既定で 10 秒。`Publisher(..., timeout=5)` または `publisher.publish(body, timeout=5)` で変更できる。`TIMEOUT` のメッセージは後から届く可能性があるため、再送する場合は重複処理に備える。

## 3. consume と ack / nack

```python
import json
from mq_lib import Consumer

consumer = Consumer(channel, queue="orders")


def handle(delivery):
    try:
        message = json.loads(delivery.body)
    except json.JSONDecodeError:
        delivery.nack(requeue=False)
        return

    try:
        print(message)  # ここで業務処理を行う
    except Exception:
        delivery.nack(requeue=True)
    else:
        delivery.ack()


consumer.consume(handle)
```

`Consumer` はキューごとに作り、`consume()` で購読を開始する。`consume()` は `MQChannel` を返す。コールバックには受信した1件を表す `Delivery` が渡される。`delivery.body` は `bytes`、`delivery.properties` はメッセージの属性。必要に応じて `delivery.exchange` と `delivery.routing_key` も参照できる。

自動 ack はしない。処理できたら `ack()`、再試行するなら `nack(requeue=True)`、再試行しないなら `nack(requeue=False)` を呼ぶ。正常に戻っても ack / nack を呼ばなければ未確認のまま。コールバックが未確認の状態で例外を出した場合と、処理枠が埋まっている場合はライブラリが `nack(requeue=True)` する。

別のキューへ転送する場合は、送信を確認してから元のメッセージを ack する。同じ `MQChannel` を Publisher と Consumer で共有できる。次は上の `handle` の代わりに登録するコールバックの例。

```python
declare_direct_queue(channel, "events", "orders_next", "orders.next")
next_publisher = Publisher(channel, exchange="events", routing_key="orders.next")


def forward(delivery):
    result = next_publisher.publish(delivery.body, properties=delivery.properties)
    if result.confirmed:
        delivery.ack()
    else:
        delivery.nack(requeue=True)
```

転送時に `properties` を渡すと `correlation_id` などを引き継げる。ライブラリが使う `x-mq-lib-publish-id` header は送信ごとに更新される。

## 4. 購読と接続の終了

```python
from threading import Event

try:
    Event().wait()  # ワーカーを動かし続ける
except KeyboardInterrupt:
    pass

consumer.stop()
channel.close()
manager.close()
```

`consume()` は購読登録後すぐに戻る。ワーカーでは上のようにプロセスを維持する。`consumer.stop()` は購読を解除し、実行中のコールバックを待つ。Channel は閉じない。`channel.close()` はその Channel だけを閉じ、`manager.close()` は接続と残りの Channel を閉じる。複数の Consumer がある場合は、それぞれを停止してから Channel を閉じる。

`stop()` が既定の 10 秒以内に終わらず `TimeoutError` を出した場合は、Channel を閉じずに処理完了後に `stop()` を再実行する。`Consumer` のコールバック内から `stop()` は呼べない。
