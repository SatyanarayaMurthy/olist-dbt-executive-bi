select 1 as mismatch where abs((select sum(item_gmv) from {{ ref('fct_orders') }})-(select sum(price) from {{ ref('fct_items') }}))>0.01
