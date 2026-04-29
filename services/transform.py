def extract_asn_dataframes(asn_data: dict) -> tuple:
    df_asn_detail = asn_data["asn_detail"].copy()
    df_allocations = asn_data["asn_item_allocations"].copy()
    df_namevalues = asn_data["asn_item_namevalues"].copy()

    return df_asn_detail, df_allocations, df_namevalues

def extract_orders_dataframes(orders_data: dict) -> tuple:
    df_orders_header = orders_data["orders_header"].copy()
    df_orders_detail = orders_data["orders_detail"].copy()
    df_order_namevalues = orders_data["order_namevalues"].copy()
    df_order_item_namevalues = orders_data["order_item_namevalues"].copy()

    return df_orders_header, df_orders_detail, df_order_namevalues, df_order_item_namevalues
