select order_id, customer_id, order_status,
cast(order_purchase_timestamp as timestamp) purchase_ts,
cast(order_delivered_customer_date as timestamp) delivered_ts,
cast(order_estimated_delivery_date as timestamp) estimated_ts
from {{ source('raw','orders') }}
