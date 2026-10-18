"""
generate_synthetic_data.py
==========================
Command-line utility to generate a synthetic aviation records CSV file.

Usage:
    python generate_synthetic_data.py --records 25000 --output data/synthetic_flights.csv
"""

import argparse
from pathlib import Path
from synthetic_data import generate_synthetic_flights


def main():
    parser = argparse.ArgumentParser(
        description="Generate synthetic flight records for aviation analytics demonstration."
    )
    parser.add_argument(
        "--records", "-n",
        type=int,
        default=25000,
        help="Number of records to generate (default: 25000)"
    )
    parser.add_argument(
        "--start-date",
        type=str,
        default="2024-01-01",
        help="Start date YYYY-MM-DD (default: 2024-01-01)"
    )
    parser.add_argument(
        "--end-date",
        type=str,
        default="2024-12-31",
        help="End date YYYY-MM-DD (default: 2024-12-31)"
    )
    parser.add_argument(
        "--cancellation-rate",
        type=float,
        default=0.028,
        help="Baseline cancellation rate fraction (default: 0.028)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="data/synthetic_flights.csv",
        help="Output CSV path (default: data/synthetic_flights.csv)"
    )
    
    args = parser.parse_args()
    
    print(f"Generating {args.records:,} synthetic flight records...")
    df = generate_synthetic_flights(
        n_records=args.records,
        start_date=args.start_date,
        end_date=args.end_date,
        cancellation_rate=args.cancellation_rate,
        random_seed=args.seed
    )
    
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    
    file_size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"Successfully generated {len(df):,} records ({file_size_mb:.2f} MB).")
    print(f"Saved to: {out_path.resolve()}")
    print("NOTE: All records are tagged with is_synthetic = True for clear provenance.")


if __name__ == "__main__":
    main()
