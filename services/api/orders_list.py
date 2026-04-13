from services.api.base_api import BaseApiService

class OrderService(BaseApiService):
    def get_order_list(self, params: dict = None):
        return self.get("/api/Order/List", params=params)