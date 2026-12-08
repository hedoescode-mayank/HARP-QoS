"""CLI: python -m harp_qos.cli {render-tc,simulate-s2,analyze-ping}"""
from __future__ import annotations

import argparse
import csv
import sys

from . import analysis, synthetic, tcplan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harp_qos")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render-tc")
    r.add_argument("--wan", required=True); r.add_argument("--ifb", required=True)
    r.add_argument("--ul", type=float, required=True); r.add_argument("--dl", type=float, required=True)
    r.add_argument("--zone", type=int); r.add_argument("--netns")
    s = sub.add_parser("simulate-s2"); s.add_argument("--csv", required=True)
    a = sub.add_parser("analyze-ping"); a.add_argument("file"); a.add_argument("--baseline", type=float, required=True)
    n = ap.parse_args(argv)
    if n.cmd == "render-tc":
        for c in tcplan.egress(n.wan, n.ul, n.netns) + tcplan.ingress(n.wan, n.ifb, n.dl, n.zone, n.netns):
            print(c)
    elif n.cmd == "simulate-s2":
        rows = synthetic.simulate_s2()
        with open(n.csv, "w", newline="") as f:
            f.write(f"# {synthetic.LABEL}\n")
            w = csv.writer(f); w.writerow(["t_s", "capacity_mbps", "rate_mbps", "rtt_ms", "state"]); w.writerows(rows)
        print(f"down {synthetic.convergence(rows, 10, 20, False)} s, up {synthetic.convergence(rows, 40, 100, True)} s  [{synthetic.LABEL}]")
    else:
        with open(n.file, encoding="utf-8") as f:
            rows = analysis.parse_ping(f.read())
        added = [x - n.baseline for _, _, x in rows]
        print(f"n={len(added)} loss={analysis.loss_fraction(rows):.3%} added_rtt p50/p95/p99 = "
              + "/".join(f"{analysis.percentile(added, q):.1f}" for q in (.5, .95, .99)) + " ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
