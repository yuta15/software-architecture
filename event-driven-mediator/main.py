import pika

def main():
    crednetials = pika.PlainCredentials(username="user", password="password")
    params = pika.ConnectionParameters("localhost", credentials=crednetials)
    connection = pika.Connection(parameters=params)
    channel = connection.channel()

    for _ in range(1000000000):
        channel.basic_publish("order.event", "event.inventory", body="Hello From Python")
    connection.close()
    # pop_queue()


def pop_queue():
    crednetials = pika.PlainCredentials(username="user", password="password")
    params = pika.ConnectionParameters("localhost", credentials=crednetials)
    connection = pika.Connection(parameters=params)
    channel = connection.channel()

    channel.queue_declare("testqueue", durable=True)
    method, properties, body = channel.basic_get("testqueue", auto_ack=False)


    if method:

        print(method)
        print(properties)
        print(body)

        channel.basic_ack(method.delivery_tag)

    connection.close()


if __name__ == "__main__":
    main()
