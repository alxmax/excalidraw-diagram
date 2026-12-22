"""How a table or column name is split into words.

The classifier and the review recognise names such as customer_key or start_date. SQL Server
schemas write the same names CustomerKey and StartDate, so both are read in one form.
"""

import re

_WORD_START = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def snake(name):
    """`name` as lower-case words joined by underscores: CustomerKey -> customer_key,
    IPAddress -> ip_address, customer_key and CUSTOMER_KEY -> customer_key."""
    # implements: REQ-DATAMODEL-920
    return _WORD_START.sub("_", name).lower()
