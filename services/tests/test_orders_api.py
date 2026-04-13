from services.api.orders_list import OrderService
import os
from dotenv import load_dotenv

load_dotenv()


def test_order_list():
    api = OrderService(
        base_url=os.getenv("BASE_URL"),
        api_key=os.getenv("API_KEY")
    )

    response = api.get_order_list()
    print(response)


if __name__ == "__main__":
    test_order_list()