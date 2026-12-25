"""Produce a static, offline HTML result dashboard from four actual probe data files."""
import argparse
import html
import json
import math
from pathlib import Path

PHASES = [
    ("baseline", "Baseline (1.0.0)"),
    ("candidate", "Candidate (1.1.0)"),
    ("incident", "Incident (1.1.0)"),
    ("recovery", "Recovery (1.0.0)"),
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--source", choices=["compose-lab", "local-demo"], required=True)
    a = p.parse_args()
    rows = []
    for key, label in PHASES:
        obj = json.loads((a.input / f"{key}.json").read_text())
        samples = obj["samples"]
        count, good = len(samples), sum(r["http_status"] == 200 for r in samples)
        if not count or count != obj["requests"] or good != obj["successful"]:
            raise ValueError(f"{key}: incomplete or inconsistent probe data")
        if obj["target_pct"] != 95:
            raise ValueError(f"{key}: expected a 95% lab target")
        ratio = 100 * good / count
        budget = math.floor(count * 5 / 100)
        rows.append((label, count, good, count-good, ratio, budget, ratio >= 95))
    total, successful = sum(r[1] for r in rows), sum(r[2] for r in rows)
    failures = total - successful
    budget = math.floor(total * 5 / 100)
    aggregate = successful * 100 / total
    body = ""
    graph = ""
    for label, count, good, bad, ratio, allowed, passes in rows:
        cls = "pass" if passes else "fail"
        body += (f"<tr><td>{html.escape(label)}</td><td>{count}</td><td>{good}</td>"
                 f"<td>{bad}</td><td>{ratio:.1f}%</td><td>{allowed}</td>"
                 f"<td class='{cls}'>{'PASS' if passes else 'FAIL'}</td></tr>")
        graph += (f"<div class='barrow'><span>{html.escape(label)}</span>"
                  f"<div class='track'><div class='fill {cls}' style='width:{ratio:.2f}%'></div>"
                  f"<div class='target'></div></div><strong>{ratio:.1f}%</strong></div>")
    source = ("Student-declared Compose lab probe data; deployment identity is verified in the separate release evidence."
              if a.source == "compose-lab" else
              "Local Python demonstration: separate loopback HTTP states, not Docker/CI/scan evidence.")
    outcome = ("Application scenario verified" if rows[0][6] and rows[1][6] and not rows[2][6] and rows[3][6]
               else "Scenario differs from expected; investigate evidence")
    content = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Campus Status - Project Results</title>
<style>
*{{box-sizing:border-box}} body{{font:16px system-ui,sans-serif;color:#203246;background:#f4f6f8;margin:0}}
main{{max-width:1060px;margin:auto;padding:32px}} h1{{margin:0 0 7px;font-size:32px}} h2{{font-size:20px;margin:0 0 16px}}
small,p{{color:#536474;line-height:1.5}} .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px;margin:24px 0}}
.card,section{{background:white;border:1px solid #d9e1e7;border-radius:12px;padding:20px}} .number{{font-size:29px;font-weight:700;margin:8px 0}}
.pass{{color:#16633b}} .fail{{color:#a12c37}} section{{margin:16px 0}} .barrow{{display:grid;grid-template-columns:180px 1fr 80px;gap:15px;align-items:center;margin:18px 0}}
.track{{height:22px;background:#e8edf1;border-radius:4px;position:relative}} .fill{{height:100%;border-radius:4px;background:#28784b}} .fill.fail{{background:#b3424e}}
.target{{position:absolute;left:95%;border-left:2px dashed #102b40;top:-4px;bottom:-4px}}
table{{width:100%;border-collapse:collapse;text-align:right;font-size:14px}} th,td{{padding:11px 6px;border-bottom:1px solid #dae2e9}} th:first-child,td:first-child{{text-align:left}} th{{background:#edf2f6}}
@media(max-width:640px){{main{{padding:16px}} .barrow{{grid-template-columns:1fr 60px}} .track{{grid-column:1/3;grid-row:2}} section{{overflow:auto}}}}
</style>
<main><small>CSS6004 / Introduction to DevOps</small><h1>Campus Status — Project Results</h1>
<p>{html.escape(source)}</p><div class="cards">
<div class="card">Aggregate availability<div class="number">{aggregate:.1f}%</div><small>95% lab target</small></div>
<div class="card">Successful requests<div class="number">{successful}/{total}</div><small>Across all four phases</small></div>
<div class="card">Failures / error budget<div class="number">{failures}/{budget}</div><small>Allowed failures at 95%</small></div>
<div class="card">Recovery availability<div class="number">{rows[3][4]:.1f}%</div><small>Verify previous release independently</small></div></div>
<section><h2>Availability by phase</h2><small>Dashed marker: 95% target. Green = meets target; red = below target.</small>{graph}</section>
<section><h2>Measured results</h2><table><thead><tr><th>Phase (planned label)</th><th>Requests</th><th>HTTP 200</th><th>Failures</th><th>SLI</th><th>Budget</th><th>Status</th></tr></thead>
<tbody>{body}</tbody></table></section>
<section><h2>{outcome}</h2><p>Interpretation: a successful recovery does not erase the incident failures.
Use the UTC evidence, release register, health responses, scan results and postmortem to justify the final deployment decision.</p>
<small>Generated from probe samples; this dashboard is not proof of a Docker deployment, a production SLA or security certification.</small></section></main></html>"""
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(content, encoding="utf-8")
    print(f"Saved {a.output}; {successful}/{total} successful; {aggregate:.1f}% aggregate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
