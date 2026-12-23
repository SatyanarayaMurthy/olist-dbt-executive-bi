select product_id, coalesce(product_category_name,'Unknown') as category
from {{ source('raw','products') }}
