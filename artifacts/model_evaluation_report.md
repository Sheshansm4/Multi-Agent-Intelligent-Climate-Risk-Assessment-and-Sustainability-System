# Model Evaluation Report

Generated at: `2026-05-28T11:19:01.617708+00:00`

## AQI
- Source: `air_daily_clean via utils.air_feature_engineering`
- Model: `HistGradientBoostingRegressor one-step held-out backtest`
- Rows: train `63,930`, test `15,983`, total `79,913`
- Cities: `87`
- Date range: `2023-11-13` to `2026-05-26`

| Metric Target | MAE | RMSE | R2 | N | Extra |
|---|---:|---:|---:|---:|---|
| target_aqi | 29.5908 | 43.6325 | 0.8292 | 15983 |  |
| pm2_5 | 15.8804 | 27.634 | 0.8274 | 15983 |  |
| pm10 | 18.3589 | 30.6757 | 0.8252 | 15983 |  |
| nitrogen_dioxide | 1.8821 | 3.2881 | 0.7792 | 15983 |  |
| sulphur_dioxide | 1.6875 | 3.1132 | 0.669 | 15983 |  |
| ozone | 11.7581 | 17.2772 | 0.681 | 15983 |  |
| carbon_monoxide | 68.037 | 130.057 | 0.8554 | 15983 |  |
| ammonia | 2.6283 | 6.7614 | 0.6288 | 9982 |  |
| aqi_category_accuracy |  |  |  |  | 0.6838 |

## WEATHER
- Source: `weather_daily_summary`
- Model: `HistGradientBoostingRegressor one-step held-out backtest`
- Rows: train `47,931`, test `11,983`, total `59,914`
- Cities: `86`
- Date range: `2024-06-29` to `2026-05-26`

| Metric Target | MAE | RMSE | R2 | N | Extra |
|---|---:|---:|---:|---:|---|
| temperature_2m | 0.7852 | 1.0533 | 0.9705 | 11983 |  |
| relative_humidity_2m | 4.8952 | 6.4824 | 0.866 | 11983 |  |
| precipitation | 0.0888 | 0.2614 | 0.1821 | 11983 |  |
| wind_speed_10m | 1.6311 | 2.1685 | 0.4943 | 11983 |  |
| pressure_msl | 1.0123 | 1.3399 | 0.9148 | 11983 |  |
| weather_risk_category_accuracy |  |  |  |  | 0.9369 |

## GHG
- Source: `city_ghg_timeseries`
- Model: `HistGradientBoostingRegressor one-step monthly held-out backtest`
- Rows: train `4,106`, test `1,027`, total `5,133`
- Cities: `87`
- Date range: `2021-01-01` to `2025-11-01`

| Metric Target | MAE | RMSE | R2 | N | Extra |
|---|---:|---:|---:|---:|---|
| emissions_ton | 45367.1329 | 101791.4203 | 0.9987 | 1027 | MAPE=5.7324% |
