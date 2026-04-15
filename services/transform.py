def extract_asn_dataframes(asn_data: dict) -> tuple:
    df_asn_detail = asn_data["asn_detail"].copy()
    df_allocations = asn_data["asn_item_allocations"].copy()
    df_namevalues = asn_data["asn_item_namevalues"].copy()

    return df_asn_detail, df_allocations, df_namevalues