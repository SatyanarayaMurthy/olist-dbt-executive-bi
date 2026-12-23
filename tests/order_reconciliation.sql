select 1 as mismatch where (select count(*) from {{ ref('fct_orders') }})<>(select count(*) from {{ source('raw','orders') }})
