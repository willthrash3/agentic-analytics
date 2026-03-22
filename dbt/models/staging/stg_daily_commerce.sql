select
    cast(row_id as text) as row_id,
    cast(metric_date as date) as metric_date,
    lower(cast(region as text)) as region,
    lower(cast(channel as text)) as channel,
    lower(cast(product_category as text)) as product_category,
    lower(cast(customer_segment as text)) as customer_segment,
    lower(cast(fulfillment_mode as text)) as fulfillment_mode,
    lower(cast(device_type as text)) as device_type,
    cast(sessions as integer) as sessions,
    cast(orders as integer) as orders,
    cast(revenue as numeric(14, 2)) as revenue,
    cast(cost as numeric(14, 2)) as cost,
    cast(returns_count as integer) as returns_count,
    cast(support_tickets as integer) as support_tickets,
    cast(scenario_key as text) as scenario_key,
    cast(scenario_note as text) as scenario_note
from {{ ref('raw_daily_commerce') }}

