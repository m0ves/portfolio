"""Generate presentation data from the exact published outputs."""
from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
free=json.loads((root/"verification/freecad.json").read_text())["cases"]
cases={}
for kind,intro,alt in [
    ("compact","Компактная модель: приборное окно, круглые вырезы и двухсекционная вентиляция.","Изометрический рендер компактного корпуса BenchCase"),
    ("wide","Широкая панель с вырезами, увеличенная монтажная пластина и два банка вентиляции.","Изометрический рендер широкого корпуса BenchCase"),
    ("service","Увеличенная высота, глухой сменный передний торец и вырезы на задней панели.","Рендер задней панели высокого корпуса BenchCase")]:
    p=root/"examples"/kind
    q=json.loads((p/"verification.json").read_text())
    c=q["configuration"]
    cases[kind]={"config":c,"name":c["name"],"intro":intro,"alt":alt,"image":"assets/"+kind+".webp",
                 "solids":len(q["parts"]),"pairs":q["all_pairs"],"clashes":len(q["clashes"]),
                 "probes":len(q["probes"]),"step":q["step_reimport"]["passed"] and free[kind]["passed"],
                 "triangles":q["glb"]["triangles"],
                 "files":{f.name: f.stat().st_size for f in p.iterdir() if f.is_file()}}
(root/"case-data.js").write_text("// Generated from verification/*.json and examples/. Do not hand-edit.\nexport const CASES = "+json.dumps(cases,ensure_ascii=False,indent=2)+";\n")
