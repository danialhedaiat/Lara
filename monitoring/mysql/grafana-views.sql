-- Read-only views for the Grafana sales dashboards. Grafana's MySQL user (grafana_reader)
-- can SELECT these views and nothing else: no wp_users, no customer names, phones or
-- addresses. SQL SECURITY DEFINER lets the views read the underlying tables for it.
-- Applied (and re-applied) by monitoring/setup.sh; safe to run again.

-- One row per order: when, status, total (store currency, as WooCommerce stores it).
CREATE OR REPLACE SQL SECURITY DEFINER VIEW lara_grafana_orders AS
SELECT
    p.ID AS order_id,
    p.post_date AS created_at,
    p.post_status AS status,
    CAST(total.meta_value AS DECIMAL(15, 0)) AS total
FROM wp_posts p
LEFT JOIN wp_postmeta total ON total.post_id = p.ID AND total.meta_key = '_order_total'
WHERE p.post_type = 'shop_order';

-- One row per product line of an order.
CREATE OR REPLACE SQL SECURITY DEFINER VIEW lara_grafana_order_lines AS
SELECT
    oi.order_id,
    p.post_date AS created_at,
    p.post_status AS status,
    CAST(product.meta_value AS UNSIGNED) AS product_id,
    oi.order_item_name AS product_name,
    CAST(qty.meta_value AS DECIMAL(10, 0)) AS qty,
    CAST(line_total.meta_value AS DECIMAL(15, 0)) AS line_total
FROM wp_woocommerce_order_items oi
JOIN wp_posts p ON p.ID = oi.order_id AND p.post_type = 'shop_order'
LEFT JOIN wp_woocommerce_order_itemmeta product
    ON product.order_item_id = oi.order_item_id AND product.meta_key = '_product_id'
LEFT JOIN wp_woocommerce_order_itemmeta qty
    ON qty.order_item_id = oi.order_item_id AND qty.meta_key = '_qty'
LEFT JOIN wp_woocommerce_order_itemmeta line_total
    ON line_total.order_item_id = oi.order_item_id AND line_total.meta_key = '_line_total'
WHERE oi.order_item_type = 'line_item';

-- Products and variations with their stock and price (WooCommerce's lookup table).
CREATE OR REPLACE SQL SECURITY DEFINER VIEW lara_grafana_products AS
SELECT
    p.ID AS product_id,
    p.post_parent AS parent_id,
    p.post_type AS type,
    p.post_status AS status,
    p.post_title AS name,
    l.sku,
    l.stock_quantity,
    l.stock_status,
    l.min_price,
    l.max_price,
    l.onsale
FROM wp_posts p
JOIN wp_wc_product_meta_lookup l ON l.product_id = p.ID
WHERE p.post_type IN ('product', 'product_variation');
