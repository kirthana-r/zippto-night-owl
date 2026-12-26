-- Zippto Night Owl: 12 Business Questions (DuckDB SQL)
-- Views expected: delivered_orders, store_nights, experiment_assignment, raw_orders, dq_report

-- Q1: Delivered orders after cleaning across all 16 weeks
SELECT COUNT(*) AS delivered_orders_all_16_weeks
FROM delivered_orders;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT
    city_clean AS city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city_clean
ORDER BY net_gmv_inr DESC;

-- Q3: Percentage of since-launch orders that are night orders
SELECT
    COUNT(*) AS total_since_launch_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;

-- Q4: Average GMV AOV for night and day orders since launch
SELECT
    day_part,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS avg_gmv_aov_inr,
    ROUND(AVG(net_gmv), 2) AS avg_net_gmv_inr
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part DESC;

-- Q5: On-time delivery percentage for night and day orders since launch
SELECT
    day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part DESC;

-- Q6: Contribution margin per order for night and day orders since launch
-- Includes all store-nights (including any zero-order store-nights) from store_nights table
WITH order_economics AS (
    SELECT
        day_part,
        is_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE
    GROUP BY day_part, is_night
),
store_night_total AS (
    SELECT SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
)
SELECT
    o.day_part,
    o.orders,
    ROUND(o.total_net_revenue / o.orders, 2) AS net_revenue_per_order,
    ROUND(o.total_rider_cost / o.orders, 2) AS rider_cost_per_order,
    ROUND(o.total_packaging_cost / o.orders, 2) AS packaging_cost_per_order,
    ROUND(CASE WHEN o.is_night THEN s.total_night_store_cost / o.orders ELSE 0.0 END, 2) AS night_store_cost_per_order,
    ROUND((o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - CASE WHEN o.is_night THEN s.total_night_store_cost ELSE 0.0 END), 2) AS total_cm_inr,
    ROUND((o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - CASE WHEN o.is_night THEN s.total_night_store_cost ELSE 0.0 END) / o.orders, 2) AS cm_per_order_inr
FROM order_economics o
CROSS JOIN store_night_total s
ORDER BY o.day_part DESC;

-- Q7: City with the most negative contribution margin per night order
WITH city_night_orders AS (
    SELECT
        city_clean AS city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city_clean
),
city_store_nights AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    s.store_nights,
    ROUND(o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.total_night_store_cost, 2) AS total_night_cm_inr,
    ROUND((o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - s.total_night_store_cost) / o.night_orders, 2) AS cm_per_night_order_inr
FROM city_night_orders o
JOIN city_store_nights s ON o.city = s.city
ORDER BY cm_per_night_order_inr ASC;

-- Q8: Night repeat rate (% of customers with >=1 night order who placed >=2 night orders since launch)
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
SELECT
    day_part,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY day_part
ORDER BY day_part DESC;

-- Q10: Number of duplicate order rows removed
SELECT
    issue_id,
    issue_name,
    affected_rows
FROM dq_report
WHERE issue_id IN ('DQ-04', 'DQ-05');

-- Q11: Number of raw rows with timestamps in UTC
SELECT
    COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE source_system = 'legacy_pos' OR created_at LIKE '%Z';

-- Q12: Night orders per assigned user in free_delivery vs control since launch, and % lift
WITH user_night_orders AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(COUNT(d.order_id), 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN delivered_orders d
        ON e.customer_id = d.customer_id
        AND d.since_launch = TRUE
        AND d.is_night = TRUE
    GROUP BY e.customer_id, e.experiment_group
),
group_stats AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM user_night_orders
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
            - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
        ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (),
        2
    ) AS lift_pct_vs_control
FROM group_stats
ORDER BY experiment_group DESC;
