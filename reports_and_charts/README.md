# Benchmark and chart outputs

## Fixed PNG names (used by Streamlit Tab 2)

- `benchmark_latency_comparison.png` — latency distribution (Mean/Median/P95/P99) by local worker concurrency.
- `benchmark_throughput_comparison.png` — batch throughput by local worker concurrency.
- `aws_cost_per_1000_comparison.png` — AWS price scenario for 1,000 images.

The first two PNGs are **local pilot measurements**, not measured AWS Lambda or ECS/Fargate results. The actual Serverless/Container benchmark CSVs were not found in the project at the time these reports were generated. See `benchmark_data_status.md`.

## Data and methodology

- `local_pipeline_pilot_raw.csv`, `local_pipeline_pilot_batches.csv`, `local_pipeline_pilot_summary.csv`: measured local pilot data.
- `aws_cost_assumptions.csv` and `AWS_COST_MODEL_ASSUMPTIONS.md`: price assumptions, formulas and exclusions for the 1,000-image scenario.
- `serverless_benchmark_template.csv` and `container_benchmark_template.csv`: expected row-wise schema for later real cloud measurements.

Regenerate with:

```powershell
py .\scripts\benchmark_local_pipeline.py --repeats 3 --levels 1 2 4
py .\scripts\build_benchmark_charts.py
```
