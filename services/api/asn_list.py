from services.api.base_api import BaseApiService


class ASNService(BaseApiService):
    def get_asn_list(self, params: dict = None):
        return self.get("/api/ASN/list", params=params)