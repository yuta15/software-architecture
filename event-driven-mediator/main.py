"""Small local example using mq_lib."""

from threading import Event

from mq_lib import ConnectionManager, Consumer, Publisher, declare_direct_queue, declare_queue


def main() -> None:
    manager = ConnectionManager("localhost", 5672, "user", "password")
    channel = manager.generate_channel()
    try:
        declare_direct_queue(channel, "order.event", "event.inventory", "event.inventory")
        publisher = Publisher(channel, "order.event", "event.inventory")
        for _ in range(1000000000):
            result = publisher.publish("Hello From Python")
            if not result.confirmed:
                raise RuntimeError(f"publish failed: {result.status.value}")
    finally:
        channel.close()
        manager.close()


def pop_queue() -> None:
    manager = ConnectionManager("localhost", 5672, "user", "password")
    channel = manager.generate_channel()
    received = Event()

    def on_message(delivery) -> None:
        print(delivery.properties)
        print(delivery.body)
        delivery.ack()
        received.set()

    consumer = Consumer(channel, "testqueue")
    try:
        declare_queue(channel, "testqueue")
        consumer.consume(on_message)
        received.wait(timeout=10)
    finally:
        consumer.stop()
        channel.close()
        manager.close()


if __name__ == "__main__":
    main()
