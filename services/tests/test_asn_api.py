from services.api.asn_list import ASNService
import os
from dotenv import load_dotenv

load_dotenv()

def test_asn():
    api = ASNService(
        base_url=os.getenv("BASE_URL"),
        api_key=os.getenv("API_KEY")
    )

    response = api.get_asn_list()
    print(response)

if __name__ == "__main__":
    test_asn()