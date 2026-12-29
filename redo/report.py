"""Builds the offline, self-contained report redo/results/clearing/clearing_report.html from the result files.
Every number is read from a result file; the sentences around them are fixed text with hedged wording. No timestamps.
Run: python -I redo/report.py"""
import base64
import csv
import html
import json
import sys
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")

D = "redo/results/clearing"


def rd(name):
    return list(csv.DictReader(open(f"{D}/{name}", encoding="utf-8")))


def pct(x, nd=0):
    return f"{100 * float(x):.{nd}f}%"


def table(rows, cols, heads=None):
    heads = heads or cols
    t = "<table><tr>" + "".join(f"<th>{html.escape(h)}</th>" for h in heads) + "</tr>"
    for r in rows:
        t += "<tr>" + "".join(f"<td>{html.escape(str(r[c]))}</td>" for c in cols) + "</tr>"
    return t + "</table>"


def main():
    S = json.load(open(f"{D}/summary.json", encoding="utf-8"))
    sel = json.load(open(f"{D}/selection.json", encoding="utf-8"))
    L = json.load(open(f"{D}/label_stats.json", encoding="utf-8"))
    per = rd("pairs_periods.csv")
    dist = {r["scope"]: r for r in rd("distance_to_line.csv")}
    grid = [r for r in rd("grid_summary.csv") if int(r["drop"]) == sel["drop_db"] and int(r["min_cells"]) == sel["min_cells"]][0]
    pics = rd("s2_pictures.csv")
    fin = S["final"]
    a = dist["aoi"]
    first_aoi = next(r for r in per if int(r["flagged_aoi"]) > 0)
    big = max(per, key=lambda r: int(r["new_in_aoi_vs_previous"]))
    ctrl_rates = [int(r["flagged_control"]) / int(r["built_control_cells"]) for r in per]
    p = S["post_hoc_persistence_aoi"]
    fl, un = L["flagged"], L["not_flagged"]
    pic_by = {x['period']: f"before {x['s2_before_date']}, after {x['s2_after_date']}" for x in pics}
    imgs = ""
    for r in per:
        b = base64.b64encode(open(f"{D}/maps/period_{int(r['period']):02d}.png", "rb").read()).decode()
        imgs += (f"<figure><img alt='period {r['period']}' src='data:image/png;base64,{b}'>"
                 f"<figcaption>Period {r['period']}: radar before {r['before_first']} to {r['before_last']}; radar after "
                 f"{r['after_first']} to {r['after_last']}. Optical dates ({pic_by[r['period']]}) are also written under each panel.</figcaption></figure>")
    h = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Makoko radar change consistent with clearing, 2025 to 2026</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:1.5em auto;padding:0 1em;line-height:1.45;color:#111}}
table{{border-collapse:collapse;margin:.6em 0;font-size:.9em}}td,th{{border:1px solid #bbb;padding:3px 7px;text-align:left}}th{{background:#eee}}
figure{{margin:1.2em 0}}img{{max-width:100%}}.box{{background:#fff4e5;border:1px solid #e0b060;padding:.6em 1em}}code{{background:#f2f2f2}}</style></head><body>
<h1>Makoko waterfront: radar change consistent with clearing, late 2025 to late 2026</h1>
<p class="box"><b>Read first.</b> Radar sees changes in how strongly the ground sends signal back. A drop where a settlement stood is
<i>consistent with</i> structures having been removed. It does not prove demolition, does not say who did it, and cannot see single
houses (cells are 10&nbsp;m; after averaging the effective detail is about 30&nbsp;m). Areas are approximate. The analysis was prepared by an AI
assistant (Claude), with code written for this task, for a human analyst; it has not been reviewed by an independent remote-sensing expert. Imagery: Sentinel-1
(radar) and Sentinel-2 (optical) from the Copernicus programme (ESA / European Commission), power-line and place data from
OpenStreetMap contributors. No local organisation was involved and no one on the ground was consulted.</p>
<h2>Headline</h2>
<ul>
<li>In the analysis box around the settlement (the AOI, defined below), about <b>{fin['ha_aoi_approx']} ha</b> (to the nearest 0.5 ha; about {round(fin['cells_aoi'], -2):,} ten-metre cells) show radar change
consistent with loss of built-up surfaces between the baseline (Sentinel-1, {S['baseline'][0]} to {S['baseline'][-1]}) and the latest composite
({S['after_groups'][-1][0]} to {S['after_groups'][-1][-1]}). Over the whole 4.3 x 5.0 km window outside the control areas the figure is about {fin['ha_window_approx']} ha, which includes shoreline outside the AOI.
Across the nine period comparisons the AOI figure ranges from {min(float(r['ha_aoi_approx']) for r in per[2:])} to {max(float(r['ha_aoi_approx']) for r in per[2:])} ha (periods 3 to 9), so the final value is one of several that move with season, water level and wind as well as with any real change.</li>
<li>Radar change was first detected in the AOI in the composite {first_aoi['after_first']} to {first_aoi['after_last']} (about {first_aoi['ha_aoi_approx']} ha). The largest increase in flagged cells (+{int(big['new_in_aoi_vs_previous']):,}) is in the composite
{big['after_first']} to {big['after_last']}. This is when change was detected, not necessarily when clearing happened; each composite spans {min(int(r['span']) for r in per)} to {max(int(r['span']) for r in per)} days, and the baseline is late wet season while some composites are dry season, which may contribute.</li>
<li>The figure could be too low (small and partial clearing is missed) or too high (false detections occur; {fl['S']} of {fl['n']} flagged cells still looked built-up in a weak optical check). The net direction is unknown.</li>
<li>Distance from the OSM power line (cell centres, AOI, approximate because the OSM line is imprecise and cells are 10 m): median about {round(float(a['median_m'])/5)*5} m, 90th percentile about {round(float(a['p90_m'])/5)*5} m, farthest about {round(float(a['max_m'])/5)*5} m. About {round(int(a['cells_beyond_30m'])/int(a['cells'])*100)}% of AOI cells lie more than 30 m, and
about {round(int(a['cells_beyond_100m'])/int(a['cells'])*100)}% more than 100 m, from the line. These are distances to the mapped line, not to any legal corridor, whose width I do not know. The press reports 30 m and 100 m setbacks; I did not check them.</li></ul>
<h2>Inputs and outputs (named)</h2>
<p>Inputs: Sentinel-1A/1D gamma0 VV, relative orbit 1, ascending, 174 passes 2020-12-08 to 2026-11-02 (S1D replaces S1A after 2026-06-28); Sentinel-2 L2A green, SWIR and cloud layer;
OSM power lines fetched 2026-11-22. Outputs, all in <code>redo/results/clearing/</code>: <code>pairs_periods.csv</code>, <code>flagged_final_cells.csv</code>, <code>flagged_polygons.geojson</code>,
<code>distance_to_line.csv</code>, <code>control_level.csv</code>, <code>calibration_rows.csv</code>, <code>grid_summary.csv</code>, <code>selection.json</code>, <code>label_stats.json</code>, <code>summary.json</code>, maps.</p>
<h2>What counts as a cleared cell (rule, applied by code)</h2>
<p>Average three consecutive radar passes (20 to 37 days counting first and last day, see table) and smooth over 3 x 3 cells. A cell counts when it was built-up in the baseline (brighter than {S['parameters']['t_built_db']} dB, a split computed from the data),
fell by at least {S['parameters']['drop_db']} dB, is no longer built-up, and belongs to a connected group of at least {S['parameters']['min_cells']} such cells.
The two settings were chosen on the validation pairs (2021 and 2022), by a rule written in advance, which favours precision over recall: an overstated area is the costlier error in a rights case. The AOI is my own analysis box
(columns 130 to 249, rows 165 to 309: E 542820 to 544020, N 717180 to 718630, UTM 31N), not a community or legal boundary.</p>
<h2>Image pairs and periods</h2>
<p>Areas in the table are rounded to the nearest 0.5 ha (so 135 cells shows as 1.5 ha). Every period compares the same baseline with a later composite, so each line is a fresh comparison, not a running total. Cells can leave the count again (water level, wind, season).</p>
{table(per, ['period','before_first','before_last','after_first','after_last','span','platforms','flagged_aoi','ha_aoi_approx','new_in_aoi_vs_previous','dropped_in_aoi_vs_previous','flagged_control'],
['period','before from','before to','after from','after to','days spanned','satellite','cells in AOI','about ha (AOI)','new vs previous','gone vs previous','cells in control areas'])}
<p>Between 2026-08-22 and 2026-09-27 there is no pass (36 days). Of the {fin['cells_aoi']:,} cells in the final map, {p['final_cells_flagged_in_at_least_5_periods']:,} were also flagged in at least 5 of the 9 periods and {p['final_cells_flagged_in_at_least_7_periods']:,} in at least 7 (periods 1 and 2 show almost no change, so this is a weak measure; descriptive, not pre-registered). Cells also drop out: up to {max(int(r['dropped_in_aoi_vs_previous']) for r in per):,} AOI cells in one step, which fits season, water level or wind effects and not only permanent change.</p>
<h2>Accuracy (R17 to R19, R21)</h2>
<p>Known-truth tests in two stable-looking mainland control areas (which I assume, but have not verified, had no clearing). Chosen settings tested on validation years (2021, 2022) and <b>held-out years (2023, 2024)</b>.</p>
<table><tr><th></th><th>validation</th><th>held-out</th></tr>
<tr><td>false detections, share of built-up control cells (no change injected)</td><td>{pct(grid['val_fp_rate'],2)}</td><td>{pct(grid['held_fp_rate'],2)}</td></tr>
<tr><td>share of injected cells found (recall), synthetic full clearing, 3-cell blocks (30 m)</td><td>{pct(grid['val_full_recall_3'])}</td><td>{pct(grid['held_full_recall_3'])}</td></tr>
<tr><td>5-cell blocks (50 m)</td><td>{pct(grid['val_full_recall_5'])}</td><td>{pct(grid['held_full_recall_5'])}</td></tr>
<tr><td>8-cell blocks (80 m)</td><td>{pct(grid['val_full_recall_8'])}</td><td>{pct(grid['held_full_recall_8'])}</td></tr>
<tr><td>8-cell blocks, partial clearing (-6 dB)</td><td>{pct(grid['val_partial_recall_8'])}</td><td>{pct(grid['held_partial_recall_8'])}</td></tr>
<tr><td>8-cell blocks found as a block (at least half the cells)</td><td>{pct(grid['val_full_blocks_8'])}</td><td>{pct(grid['held_full_blocks_8'])}</td></tr></table>
<p>The controls are mainland land, not water settlement; performance over stilted housing on water is untested. So: large cleared patches are found as patches but only about half to two thirds of their cells are marked; patches of 30 m or less are mostly missed; partial clearing is largely missed.
The settings sit at the edge of the tested grid. On the real target pairs the control areas flagged {pct(min(ctrl_rates),2)} to {pct(max(ctrl_rates),2)} of their built-up cells, up to about twice the held-out figure (the controls are only assumed stable); that is the best available
estimate of false detections. It is higher in the later composites (periods 7 to 9); the cause is not established.</p>
<h3>Check against optical imagery (R10 to R14)</h3>
<p>I labelled {fl['n'] + un['n']} random cells, shown blind to the radar result, against Sentinel-2 images dated {pics[-1]['s2_before_date']} and {pics[-1]['s2_after_date']} (G = built-up pattern gone or much darker, S = still built-up, U = unclear).
Of {fl['n']} flagged cells, {fl['G']} were G, {fl['S']} S, {fl['U']} U: {pct(L['precision_excluding_unclear']['share'])} looked darker or less built-up (95% interval {pct(L['precision_excluding_unclear']['wilson95'][0])} to {pct(L['precision_excluding_unclear']['wilson95'][1])}). This is not a measured precision for demolition: the optical rule cannot separate demolition from vegetation, haze or season.
Of {un['n']} unflagged built-up cells, {un['G']} were G, {un['S']} S and {un['U']} U. About half of the clear unflagged cells also looked darker or smoother in the optical image. Either the radar misses a lot of change or my optical rule also reacts to haze and season; this check cannot tell which.
Only one labeller (me) has labelled so far; the user's second-labeller sheet is <code>labels/label_sheet.csv</code> and agreement is not yet known. The optical images are 10 m, false colour (no red or blue band is saved for most dates), partly hazy. The single labeller is the same AI that ran the analysis. Treat these labels as a weak check, not as ground truth.</p>
<h2>Before and after pictures</h2>
<p>One picture per period. Top: Sentinel-2 (SWIR in red over green; dark red-brown texture is built-up or vegetated, black or teal is water). Bottom: Sentinel-1 radar, bright means strong return. Magenta marks cells flagged in that period. Yellow is the OSM power line.</p>
{imgs}
<h2>Limits (R06, R22)</h2>
<ul><li>One radar orbit, 10 m cells, 3 x 3 smoothing and 3-pass averages: dates are ranges and small structures are invisible.</li>
<li>Radar change is not told apart from sand fill, flooding, tide, wind or vegetation. Optical images are partly cloudy or hazy; the last optical date is {pics[-1]['s2_after_date']}.</li>
<li>S1A has no pass after 2026-06-28; S1D data are used from 2026-07-05 and a systematic offset is not excluded (control-area levels in <code>control_level.csv</code> show no large step).</li>
<li>The AOI and control areas are my choices; controls are assumed stable. OSM has no boundary for Makoko and its line may be incomplete or imprecise.</li>
<li>The threshold sits at the edge of the tested grid. The accuracy tests use synthetic and control areas, not demolished buildings, and the optical check is one labeller.</li>
<li>No ground photographs, interviews, official account or local-partner review were used (R01, R29, R31 not met), so timing, cause and the people affected are not established. Risk and privacy assessment (R25 to R27): this map shows where radar change consistent with clearing was detected; it could be misused to target people or sites; no personal data are in it, and it has not been published.</li></ul>
</body></html>"""
    open(f"{D}/clearing_report.html", "w", encoding="utf-8", newline="\n").write(h)
    print("report", len(h))


if __name__ == "__main__":
    main()
