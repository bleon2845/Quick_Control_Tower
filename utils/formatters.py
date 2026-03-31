def format_number(number, decimals=0):
    try:
        number = float(number)
    except:
        return "0"

    return f"{number:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")