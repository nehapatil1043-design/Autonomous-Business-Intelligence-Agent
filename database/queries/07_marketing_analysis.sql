-- Q1 Campaign ROI ranking
SELECT campaign_name, channel, spend, conversions, ROUND(attributed_revenue, 0) AS attributed_revenue, ROUND(roi, 2) AS roi,
       RANK() OVER (ORDER BY roi DESC) AS roi_rank FROM v_campaign_performance ORDER BY roi_rank;

-- Q2 Channel efficiency
SELECT channel, SUM(spend) AS spend, SUM(conversions) AS conversions, ROUND(SUM(spend) * 1.0 / NULLIF(SUM(conversions), 0), 2) AS cost_per_conversion,
       ROUND(SUM(attributed_revenue) / NULLIF(SUM(spend), 0), 2) AS roas
FROM v_campaign_performance GROUP BY channel ORDER BY roas DESC;

-- Q3 Campaigns that lost money
SELECT campaign_name, spend, attributed_profit FROM v_campaign_performance WHERE attributed_profit < spend ORDER BY spend - attributed_profit DESC;
