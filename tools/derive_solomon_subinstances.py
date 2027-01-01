"""Derive the Solomon 25- and 50-customer instances from the 100-customer files.

The SINTEF TOP pages define the 25- and 50-customer instances as "the first 25 / 50
customers of the 100-customer instances" (https://www.sintef.no/projectweb/top/vrptw/25-customers/).
This script writes them under data/raw/solomon25 and data/raw/solomon50 with names
<stem>_25.txt / <stem>_50.txt, so the ETL picks them up and instance names stay unique
(C101_25, C101_50, ...). They sit outside data/raw/solomon on purpose: the solver CLIs scan
data/raw/solomon and must keep running on the 56 original 100-customer instances. Idempotent:
re-running overwrites the derived files only.

    python tools/derive_solomon_subinstances.py
"""

from __future__ import annotations

from pathlib import Path

RAW_ROOT = Path(__file__).resolve().parent.parent / "data" / "raw"


def _customer_lines(lines: list[str]) -> list[str]:
    out = []
    for line in lines:
        parts = line.split()
        if len(parts) == 7 and all(part.lstrip("-").replace(".", "", 1).isdigit() for part in parts):
            out.append(line)
    return out


def derive(source: Path, n: int, out_dir: Path) -> Path:
    lines = source.read_text(encoding="utf-8").splitlines()
    customers = _customer_lines(lines)
    if len(customers) != n_customers(lines) + 1:
        raise ValueError(f"{source.name}: customer rows {len(customers)}")
    first = lines.index(customers[0])
    header = lines[:first]
    header[0] = f"{source.stem}_{n}"
    keep = [line for line in customers if int(line.split()[0]) <= n]
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{source.stem}_{n}.txt"
    out.write_text("\n".join(header + keep) + "\n", encoding="utf-8")
    return out


def n_customers(lines: list[str]) -> int:
    customers = _customer_lines(lines)
    return len(customers) - 1  # minus the depot


def main() -> None:
    sources = sorted((RAW_ROOT / "solomon" / "In").glob("*.txt"))
    if not sources:
        raise SystemExit(f"no 100-customer files under {RAW_ROOT / 'solomon' / 'In'}")
    for n in (25, 50):
        out_dir = RAW_ROOT / f"solomon{n}"
        for source in sources:
            if n_customers(source.read_text(encoding="utf-8").splitlines()) != 100:
                continue
            derive(source, n, out_dir)
        print(f"derived {len(list(out_dir.glob('*.txt')))} files for {n} customers -> {out_dir}")


if __name__ == "__main__":
    main()
