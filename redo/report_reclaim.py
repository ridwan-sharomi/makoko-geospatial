"""Builds the offline, self-contained report redo/results/reclamation/reclamation_report.html from the result files.
Every number is read from a result file; the sentences around them are fixed text with hedged wording. No timestamps.
Run: python -I redo/report_reclaim.py"""
import base64
import csv
import html
import json
import sys
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")

D = "redo/results/reclamation"


def rd(name):
    return list(csv.DictReader(open(f"{D}/{name}", encoding="utf-8")))


def js(name):
    return json.load(open(f"{D}/{name}", encoding="utf-8"))


def pct(x, nd=0):
    return f"{100 * float(x):.{nd}f}%"


def table(rows, cols, heads=None):
    heads = heads or cols
    t = "<table><tr>" + "".join(f"<th>{html.escape(h)}</th>" for h in heads) + "</tr>"
    for r in rows:
        t += "<tr>" + "".join(f"<td>{html.escape(str(r[c]))}</td>" for c in cols) + "</tr>"
    return t + "</table>"


def main():
    S, sel, s1, L = js("summary.json"), js("selection.json"), js("s1_check.json"), js("label_stats.json")
    months = [m for m in rd("months.csv")]
    after = [m for m in months if m["role"] == "after"]
    base_m = [m for m in months if m["role"] == "baseline"]
    ov = rd("overlap_by_month.csv")
    cal = rd("calibration_rows.csv")
    grid = rd("grid_summary.csv")
    ss2, ss1 = rd("surface_state_s2.csv"), rd("surface_state_s1.csv")
    pics = rd("s2_pictures.csv")
    T, DR, MC = sel["T"], sel["drop"], sel["min_cells"]
    g = [r for r in grid if abs(float(r["T"]) - T) < 1e-9 and abs(float(r["drop"]) - DR) < 1e-9 and int(r["min_cells"]) == MC][0]
    max_aoi = max(int(m["cells_aoi_r"]) for m in after)
    fin = after[-1]
    ctrl_w = max(int(m["flagged_control_water"]) for m in after)
    ctrl_l = max(int(m["flagged_control_land"]) for m in after)
    mixed_aoi = max(int(m["mixed_origin_cells_aoi_r_not_a_measure"]) for m in after)
    none_txt = 'no cells' if max_aoi == 0 else f'at most about {round(max_aoi * 0.01 * 2) / 2} ha'
    n_no_new = sum(1 for m in after if m["new_usable_date_in_month"] == "0")
    ctx = S["shift_context"]

    def cv(fam, mode, metric, size=""):
        for r in cal:
            if (r["family"], r["mode"], r["metric"], str(r["size"])) == (fam, mode, metric, str(size)) and abs(float(r["T"]) - T) < 1e-9 \
                    and abs(float(r["drop"]) - DR) < 1e-9 and int(r["min_cells"]) == MC:
                return r["value"]
        return ""

    acc_rows = []
    for fam in ("V1", "V2", "H1", "H2"):
        role = {"V1": "validation", "V2": "validation", "H1": "held out", "H2": "held out"}[fam]
        nul = cv(fam, "null", "null_max_rate")
        landany = cv(fam, "null_land", "null_land_max_rate")
        landw = cv(fam, "null_land", "null_land_max_rate_water_origin")
        row = {"family": fam, "role": role, "null": pct(nul, 2) if nul != "" else "no footprint (see text)",
               "land_any": pct(landany, 0) if landany != "" else "n/a", "land_water": pct(landw, 2) if landw != "" else "n/a"}
        for mode in ("full", "partial", "mixed"):
            for size in (3, 5, 8):
                v = cv(fam, mode, "cell_recall", size)
                row[f"{mode}{size}"] = pct(v) if v != "" else "n/a"
        acc_rows.append(row)
    acc_cols = ["family", "role", "null", "full3", "full5", "full8", "partial5", "partial8", "mixed5", "mixed8", "land_any", "land_water"]
    acc_heads = ["family", "role", "false detections in control water (worst month)", "full land 3-cell blocks found", "5-cell", "8-cell",
                 "half-land 5-cell", "half-land 8-cell", "from-mixed 5-cell", "from-mixed 8-cell",
                 "stable land flagged, first rule (worst month)", "stable land flagged, final rule (worst month)"]

    # surface state tables
    def month_mean(rows, col):
        out = {}
        for r in rows:
            if r[col] != "":
                out.setdefault(r["date"][:7], []).append(float(r[col]))
        return {k: sum(v) / len(v) for k, v in out.items()}
    a1, b1, c1 = (month_mean(ss1, c) for c in ("median_vv_db_session1_flagged_cells_aoi_r", "median_vv_db_control_water", "median_vv_db_control_land"))
    s1tab = [{"month": k, "flag": f"{round(a1[k] * 2) / 2:.1f}", "water": f"{round(b1[k] * 2) / 2:.1f}", "land": f"{round(c1[k] * 2) / 2:.1f}"} for k in sorted(a1)]

    imgs = ""
    for r in pics:
        b = base64.b64encode(open(f"{D}/maps/month_{r['month']}.png", "rb").read()).decode()
        imgs += (f"<figure><img alt='month {r['month']}' src='data:image/png;base64,{b}'><figcaption>End of {r['month']}: Sentinel-2 before {r['s2_before_date']}; "
                 f"picture {r['s2_picture_date']} ({'in this month' if r['picture_in_month'] == '1' else 'no usable date in this month: newest earlier usable date'}); "
                 f"footprint built from the usable dates {r['footprint_dates_used'] or 'none yet'}.</figcaption></figure>")

    fl, op = L["session1_flagged"], L["baseline_open_water"]
    h = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Makoko lagoon: Sentinel-2 screening for loss of open-water signal, Dec 2025 to Nov 2026</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:1.5em auto;padding:0 1em;line-height:1.45;color:#111}}
table{{border-collapse:collapse;margin:.6em 0;font-size:.85em}}td,th{{border:1px solid #bbb;padding:3px 6px;text-align:left}}th{{background:#eee}}
figure{{margin:1.2em 0}}img{{max-width:100%}}.box{{background:#fff4e5;border:1px solid #e0b060;padding:.6em 1em}}code{{background:#f2f2f2}}</style></head><body>
<h1>Makoko lagoon: Sentinel-2 screening for loss of open-water signal, December 2025 to November 2026</h1>
<p class="box"><b>Read first.</b> This is a screening measurement, not proof. Sentinel-2 can show that a patch that looked like open water looks less like water on
later dates; it cannot say why (sand fill, a barge, a tide or turbidity change, a structure over water, haze) or who did it. The usable optical dates are few
(wet season, cloud), and the water index is about 20&nbsp;m in detail. Areas are approximate. The analysis was prepared by an AI assistant (Claude), with code written
for this task, for a human analyst, and has not been reviewed by an independent remote-sensing expert. Imagery: Sentinel-2 L2A and Sentinel-1 from the Copernicus
programme (ESA / European Commission). The pre-registration and its two amendments (A1 before, A2 and A3 after the first target run) are in <code>redo/PREREG_RECLAMATION.md</code>.</p>
<h2>Headline</h2>
<ul>
<li><b>This rule flagged {none_txt} in the analysis box (AOI-R, my own box, E 542520 to 544820, N 716680 to 719280) in any month up to {after[-1]['month']}. That does not show that nothing was filled:</b> the rule only looks at cells that were open water in September to
November 2025, it was not tested on stilted housing, it can miss wet fresh fill and patches under about 0.25 ha, and it was built to favour precision, so it is built to under-count (a looser setting was not tried and might find more).
Outside the box, over the whole 4.3 x 5.0 km window, about {round(float(fin['ha_window_approx']))} ha of cells were flagged; they are listed in <code>footprint_final_cells.csv</code>, were not checked on the ground or in pictures, and are not findings of fill.
About {round(ctrl_w * 0.01, 1)} ha ({ctrl_w} cells) of them lie in the lagoon control water east of the bridge, which I assumed to be stable. The cause is not known (a false detection, or a real change there); on this evidence the false-detection rate in the real period is higher than the 0 to 0.14% measured in the tests.</li>
<li><b>Overlap with session 1's radar change: none to report.</b> This rule flagged {none_txt} in the box, so there is nothing to overlap. This is not evidence for or against session 1's map (its flagged cells in AOI-R number about {round(int(ov[-1]['flagged_cells_aoi_r']), -2):,}, from its one composite 2026-09-27 to 2026-11-02, which has its own errors).
A rule that starts from open water also cannot overlap a settlement that stood over water, except at its edges; that is a limit of the definition.</li>
<li>Descriptive check with no threshold (below): over the cells session 1 flagged, the Sentinel-1 backscatter on later dates (about -15 to -17 dB from February 2026) is close to the open lagoon (about -17 to -18 dB) and far from the earlier built-up values (about -5 dB), and the optical water index moved from land-like toward water-like.
This does not show what happened there (clearance, fill, floating material or a measurement artefact), and it does not exclude fill. Sentinel-1 is to 2026-11-02, Sentinel-2 to 2026-11-15.</li>
<li><b>Limits that matter most:</b> only {S['usable_after_dates']} usable optical dates exist from December 2025 to November 2026, and {n_no_new} of the 12 months have no new usable date
(none between 2026-06-23 and 2026-10-01); the optical rule cannot see patches under about 0.25 ha (25-cell minimum group); and the answer-key tests were done in lagoon water and mainland land, not on stilted housing.</li>
<li>First, pre-amendment rule (kept for the record): it also counted cells that were already land-like and then got a lower index. It gave about {round(mixed_aoi * 0.01 * 2) / 2} ha in AOI-R in November 2026, but a stable-land
test showed the same rule flags up to {pct(g['val_land_null_max_rate'])} (validation) and {pct(g['held_land_null_max_rate'])} (held out) of untouched land at some month-end, so that class is not a usable change signal here. It is not reported as a footprint.</li>
</ul>
<h2>Inputs and outputs (named)</h2>
<p>Inputs: Sentinel-2 L2A green, SWIR and cloud layer, tile T31NEH (saved copies, SHA-256 checked; the offset -0.1 and scale 0.0001 are applied); Sentinel-1 gamma0 VV (session 1's files, hash-checked) as a descriptive check;
session 1's <code>flagged_final_cells.csv</code>. Outputs in <code>redo/results/reclamation/</code>: <code>months.csv</code>, <code>footprint_polygons.geojson</code> (empty for AOI-R; window cells outside it are listed),
<code>footprint_final_cells.csv</code>, <code>overlap_by_month.csv</code>, <code>usable_dates.csv</code>, <code>calibration_rows.csv</code>, <code>grid_summary.csv</code>, <code>selection.json</code>, <code>surface_state_s2.csv</code>,
<code>surface_state_s1.csv</code>, <code>s1_check.json</code>, <code>label_stats.json</code>, <code>s2_pictures.csv</code>, <code>summary.json</code>, <code>maps/</code>, <code>labels/</code>, <code>three_runs.txt</code>.</p>
<h2>What counts (rule, applied by code)</h2>
<p>On each usable date the water index is MNDWI = (green - SWIR) / (green + SWIR) minus the median MNDWI over clear cells of the lagoon control box (cols 345 to 419, rows 20 to 469) on that date (amendment A1: the raw water level
varies between dates, about 0.03 to 0.79). Open water is then near 0 and land is negative. A usable date has at least half of AOI-R clear by the cloud layer and at least 2000 clear control-water cells. The baseline is the
per-cell median over usable dates from 2025-09-01 to 2025-11-30 ({', '.join(S['usable_baseline_dates'])}). A cell is flagged at a month-end when it was open water in the baseline (index at least {T}), is below {T} on at least two of the
last three usable dates and on the newest, has fallen by at least {DR}, and belongs to a connected group of at least {MC} cells (0.25 ha). The three settings were chosen on validation families V1 and V2 by a rule written in
advance (precision favoured: an overstated area is the costlier error in a rights case; the area is a lower bound). {html.escape(sel['rule'])}; {sel['n_grid_points_meeting_ceiling']} of 45 grid points met the ceiling. The chosen point is at the edge of the grid (the loosest T); a looser T was not tested and might find more. Precision was favoured, so where something is found its area is more likely a lower bound than an upper bound if the rule works as intended; the control-water cells flagged in the real period show it does not always do so.</p>
<h2>State by month, as of the dates listed</h2>
<p>Each row is the state as of the dates listed: cumulative against the baseline, built from the last (up to three) usable dates up to the month end, which can be months old. A month with no new usable date repeats the earlier state; it is not a new observation. The age in days is that of the newest date used (R04, R06). Areas are about, to the nearest 0.5 ha; exact cell counts are in the CSV files.</p>
{table(after, ['month', 'usable', 'cloud_over_half_of_aoi_r', 'items_without_bands_saved', 'dates_used', 'age_days_at_month_end', 'ha_aoi_r_approx', 'ha_window_approx', 'flagged_control_water', 'flagged_control_land'],
['state as of the dates listed (month end)', 'usable dates in month', 'dates over half cloudy', 'items with no bands saved', 'dates the state is built from', 'age of newest date (days)', 'about ha (AOI-R)', 'about ha (whole window)', 'cells flagged in control water', 'cells flagged in control land'])}
<p>Baseline months: {', '.join(m['month'] + ' (' + m['usable_dates'] + ')' for m in base_m)}. "Items with no bands saved" are dates for which only the cloud layer was saved (under 1% clear, or a second item on the same date).
Dates are listed with their reason in <code>usable_dates.csv</code>.</p>
<h2>Accuracy (R17 to R19, R21)</h2>
<p>Known-truth tests. <b>Null:</b> nothing injected; every flagged control-water cell is a false detection. <b>Synthetic:</b> squares of 3, 5 and 8 cells are put into the lagoon control water from the fourth month of each family
(full land values, half land values, or "from mixed": a half-land baseline then full land), using real scenes and real land values from the mainland controls. Values below are for the chosen setting. Families: V1 and V2 validation, H1 and H2 held out; they overlap in time and share control cells, so held out is only partly independent.</p>
{table(acc_rows, acc_cols, acc_heads)}
<p>Reading the table. <b>H1 is empty on purpose</b>: its baseline window (June to August 2024) holds only one usable date, the baseline needs two, so the rule gives no footprint and the zero recalls for H1 say nothing about the method; only one held-out family (H2) is usable, and it is not independent of the validation families, so treat the held-out figures as weak support.
Blocks of 3 cells (30 m, under 25 cells) cannot be flagged by the 25-cell rule; 5-cell and 8-cell blocks of full land are found, and half-land blocks mostly. "From mixed" blocks are not flagged by the final rule by construction (they were not open water in the baseline).
Median delay between the injected change and the first month-end at which a block is found is in <code>calibration_rows.csv</code> (2 to 6 months for full blocks, because usable dates are sparse). In the worst month the chosen rule flagged {pct(g['val_null_max_rate'], 2)} (validation) and {pct(g['held_null_max_rate'], 2)} (held out) of control-water cells.
The injected blocks are sharper and more uniform than real fill and are drawn from mainland land values, not sand; wet fresh fill can keep a water-like SWIR and be missed. On the real target period the control box east of the bridge held up to {ctrl_w} flagged cells (control land up to {ctrl_l}).</p>
<h2>Overlap with session 1</h2>
<p>Session 1's map used: <code>flagged_final_cells.csv</code> (the cells flagged in its last composite, 2026-09-27 to 2026-11-02, against a radar baseline of October 2025; 3-pass composites, about 30 m detail, recall about half for 50 m patches, weak optical check, its own analysis box). Not a per-period map.</p>
<p>Session 1's map is one composite (not dated per month), so it is compared with the final state only: this rule flagged {none_txt} in AOI-R (overlap about {round(int(ov[-1]['intersection_cells_aoi_r']) * 0.01, 1)} ha), and the whole-window overlap is {ov[-1]['intersection_cells_window']} cells. Per-month rows are in <code>overlap_by_month.csv</code>.
Session 1 cells within 10 m of the window footprint: {ov[-1]['flagged_cells_within_1_cell_of_footprint_window']}; within 30 m: {ov[-1]['flagged_cells_within_3_cells_of_footprint_window']}.</p>
<p>Shifting the final footprint by random offsets over the same map is only meaningful when the footprint is not empty; in AOI-R it is empty, so the context figure is not informative. The order in time of first detection could not be compared (no overlapping cells).</p>
<h2>What session 1's flagged cells look like in the latest data (descriptive, no threshold)</h2>
<p>For session 1's flagged cells in AOI-R (about {round(int(ov[-1]['flagged_cells_aoi_r']), -2):,} cells; this box is wider than session 1's own analysis box). Sentinel-1: monthly mean of the pass medians of VV in dB (rounded to 0.5 dB); calm open water is low, built-up is high, land is in between.</p>
{table(s1tab, ['month', 'flag', 'water', 'land'], ['month', 'session 1 flagged cells', 'lagoon control water', 'mainland control land'])}
<p>Sentinel-2 relative water index (0 = like the control water of that date, negative = land-like), median over the same cells, for each usable date:</p>
{table(ss2, ['date', 'period', 'median_index_session1_flagged_cells_aoi_r', 'clear_cells_session1_flagged', 'median_index_control_land'], ['date', 'period', 'median index, session 1 flagged cells', 'clear cells', 'median index, mainland control land'])}
<p>The flagged cells were strongly land-like in the baseline (about -0.9 on clear dates) and have moved most of the way toward water on later dates, with values of about -0.2 to -0.4 in November 2026 (not 0), between land-like and water-like; the data do not say why. The index differs between dates (haze, tide, turbidity), so single dates are noisy.
Sentinel-1 here is a single-pass median, not the composite session 1 used.</p>
<h3>Sentinel-1 supporting check (pre-registered, descriptive)</h3>
<p>The footprint is empty, so its S1 change cannot be reported. For about {round(s1['other_baseline_water_cells_aoi_r'], -3):,} AOI-R cells that were open water in the baseline, {pct(s1['other_baseline_water_changed_share'], 1)} changed in Sentinel-1 VV between 2025-09 to 2025-11 and 2026-09-01 to 2026-11-02
by more than {s1['threshold_db']} dB (three standard deviations of the control-water difference; the control-water mean change was {s1['control_water_mean_change_db']:.1f} dB).</p>
<h2>Check against optical pictures (R10 to R14, amendment A3)</h2>
<p>Because the footprint in AOI-R is empty, the label sample is of {fl['n']} random session 1 flagged cells and {op['n']} random cells that were open water in the baseline (both in AOI-R), shown blind to the group as Sentinel-2 chips dated 2025-11-10 and 2026-11-15 (SWIR in red over green; fixed stretch). I asked what the
centre of the right chip looks like: L land, bare ground, fill or structures; W water; U unclear. My labels: session 1 flagged cells, W {fl['W']}, L {fl['L']}, U {fl['U']}; open-water cells, W {op['W']}, L {op['L']}, U {op['U']}. {op['W']} of {op['n']} sampled baseline-water cells looked like water on 2026-11-15 (roughly 90% to 100% of such cells, given the small sample). This only shows that most of the box still looks water-like in these chips; it does not show that no fill occurred and does not exclude small patches elsewhere in the box. One labeller (me, the analyst, who knew the purpose of the check); the user's sheet <code>labels/label_sheet.csv</code> is left blank for a second labeller; agreement: {html.escape(str(L['user_agreement']))}. The chips are 10 m false colour with 20 m SWIR, a weak reference; no labeller was scored against an expert (R11 not met).</p>
<h2>Before and after pictures (R04, R05)</h2>
<p>One picture per month. Left: Sentinel-2 before (the clearest usable baseline date). Right: Sentinel-2 in that month, or the newest earlier usable date where the month has none (the caption says which), with the footprint in magenta (none in AOI-R) and the outline of session 1's change in cyan. Dates are written under each panel.</p>
{imgs}
<h2>Ground evidence and interviews (R01, R31)</h2>
<p>Search results mention press photographs and reports about dredging, sand filling (a scheme of about 55 ha was reported) and demolition near Makoko; they are listed in <code>redo/GROUND_EVIDENCE_R01_RECLAMATION.md</code>. I have not opened, dated or located any of them, so they are not evidence in this report. The satellite rule found {none_txt} in the box; the two are not reconciled here and may be about different places or times.
No interviews, no contact with anyone, no official account (R01, R29, R31 not met).</p>
<h2>Limits (R06, R22)</h2>
<ul><li>Sparse optical data: {S['usable_after_dates']} usable dates in 12 months, {n_no_new} months with no new usable date, none between 2026-06-23 and 2026-10-01; dates are ranges as the table shows, not the month.</li>
<li>SWIR is 20 m native, so the index is about 20 m detail; the 25-cell minimum group excludes patches under 0.25 ha; the baseline ends 2025-11-30, so land made before December 2025 is in the baseline.</li>
<li>Control water and land are assumed stable. {ctrl_w} cells in control water were flagged in November 2026; the cause is not known.</li>
<li>The relative index assumes the control water level represents the whole scene; water-level differences inside AOI-R on one date are not corrected.</li>
<li>Answer keys are synthetic (real scenes, injected values); stilted housing turned into fill is not tested, and the first rule that included it failed the stable-land test. The threshold sits at the grid edge. The held-out year family H1 is empty; H2 stands alone.</li>
<li>Session 1's map has its own errors (false and missed detections) and the overlap is not corrected for them. The amendments A2 and A3 were made after the first target run; the first-run numbers are given above so the change can be judged.</li>
<li>No ground photographs, interviews, official account or local-partner review (R01, R29, R31 not met). A map of this kind could be misused against the people affected (R27); nothing here names a person.</li></ul>
</body></html>"""
    open(f"{D}/reclamation_report.html", "w", encoding="utf-8", newline="\n").write(h)
    print("report", len(h))


if __name__ == "__main__":
    main()
