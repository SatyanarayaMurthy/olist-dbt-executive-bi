select * from {{ ref('fct_items') }} where price<0 or freight<0 or price is null or freight is null
