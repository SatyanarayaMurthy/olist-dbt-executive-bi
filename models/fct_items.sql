select order_id, order_item_id, product_id, cast(price as decimal(18,2)) price,
cast(freight_value as decimal(18,2)) freight
from {{ source('raw','items') }}
