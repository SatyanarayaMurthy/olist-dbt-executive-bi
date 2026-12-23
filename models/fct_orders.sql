with items as (
 select order_id, sum(price) as item_gmv, count(*) as item_count
 from {{ ref('fct_items') }} group by order_id
)
select o.*, c.customer_unique_id,c.state,coalesce(i.item_gmv,0) as item_gmv,
coalesce(i.item_count,0) as item_count,
case when o.delivered_ts is not null and o.estimated_ts is not null then
 case when cast(o.delivered_ts as date)>cast(o.estimated_ts as date) then 1 else 0 end end as late,
case when o.delivered_ts>=o.purchase_ts then {{ dbt.datediff('o.purchase_ts','o.delivered_ts','day') }} end as delivery_days
from {{ ref('stg_orders') }} o join {{ ref('dim_customers') }} c on c.customer_id=o.customer_id
left join items i on o.order_id=i.order_id
