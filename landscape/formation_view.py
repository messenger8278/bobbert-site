"""Accessible interactive locality map and public filing list."""
from collections import Counter
from html import escape
import json
from pathlib import Path

BOUNDARIES = Path(__file__).with_name("formation-boundaries.json")

def render_formations(data):
    geometry=json.loads(BOUNDARIES.read_text())
    records=data["records"]
    localities=data["localities"]
    counts=Counter(r["locality"] for r in records)
    max_count=max(counts.values(),default=1)
    paths=[]
    options=['<option value="">All localities</option>']
    for fips,name in sorted(localities.items(),key=lambda item:(item[1].endswith("City"),item[1])):
        count=counts[fips]
        level=0 if count==0 else 1+min(3,int(4*count/max_count))
        paths.append(f'<path d="{escape(geometry["paths"][fips],quote=True)}" class="formation-area level-{level}" data-locality="{fips}" tabindex="0" role="button" aria-pressed="false" aria-label="{escape(name)}: {count} registrations"><title>{escape(name)}: {count} registrations</title></path>')
        options.append(f'<option value="{fips}">{escape(name)} ({count})</option>')
    rows=[]
    for r in records:
        rows.append(f'<tr data-locality="{r["locality"]}" data-type="{escape(r["type"],quote=True)}"><td>{escape(r["name"])}</td><td>{escape(localities[r["locality"]])}</td><td>{escape(r["type"])}</td><td>{escape(r["date"])}</td></tr>')
    types=sorted({r["type"] for r in records})
    type_options=''.join(f'<option>{escape(t)}</option>' for t in types)
    count=len(records)
    prior=data["previous_count"]
    change=(count-prior)/prior*100 if prior else None
    delta=f'{change:+.1f}%' if change is not None else '—'
    return f"""
<section class="block formation-report">
<link rel="stylesheet" href="/landscape-reports/formations.css?v=3">
<h2>Formation activity</h2>
<p><strong>Reporting period:</strong> {escape(data["start"])} through {escape(data["end"])}. Backfilled from the {escape(data["snapshot"])} Mapper snapshot; not a contemporaneous count.</p>
<div class="formation-metrics"><div><strong>{count}</strong><span>New registrations</span></div><div><strong>{prior}</strong><span>Previous week</span></div><div><strong>{delta}</strong><span>Week over week</span></div></div>
<h2>Explore the region</h2>
<p>Select a locality on the map or use the filters to see business names for this reporting week.</p>
<div class="formation-map"><svg viewBox="{geometry["viewBox"]}" role="group" aria-label="Interactive GO Virginia Region 2 locality map">{''.join(paths)}</svg>
<div class="formation-legend"><span><i class="level-0"></i> No registrations</span><span><i class="level-1"></i> Fewer</span><span><i class="level-4"></i> More</span></div></div>
<div class="formation-filters">
<label>Locality<select id="formation-locality">{''.join(options)}</select></label>
<label>Entity type<select id="formation-type"><option value="">All entity types</option>{type_options}</select></label>
<label>Business name<input id="formation-search" type="search" placeholder="Search registrations"></label>
<button id="formation-reset" type="button">Reset filters</button></div>
<p id="formation-results" role="status" aria-live="polite">{count} registrations</p>
<div class="table-scroll formation-table" role="region" aria-label="Business registrations" tabindex="0"><table><thead><tr><th>Business name</th><th>Locality</th><th>Entity type</th><th>Registration date</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p class="sources">Map boundaries: Virginia locality boundaries from the existing Crump/Mapper dataset. Registrations are assigned by verified principal-office locality; unverified records are excluded. Public filing names only; no street addresses, contacts or internal recruitment data.</p>
<script src="/landscape-reports/formations.js" defer></script>
</section>"""
