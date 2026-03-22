select
    row_id,
    metric_date,
    region,
    channel,
    product_category,
    customer_segment,
    fulfillment_mode,
    device_type,
    sessions,
    orders,
    revenue,
    cost,
    revenue - cost as gross_margin,
    returns_count,
    support_tickets,
    scenario_key,
    scenario_note
from {{ ref('stg_daily_commerce') }}

