"""Acrescenta páginas e visuais PBIR ao projeto criado no Power BI Desktop."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "powerbi/ona_cnes_bi.Report/definition/pages"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"
EST = "public bi_estabelecimentos"
SERV = "public bi_servicos_ona"
MUN = "public bi_municipios"


def projection(table, column):
    return {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}},
        "queryRef": f"{table}.{column}", "nativeQueryRef": column, "active": True,
    }


def visual(name, kind, x, y, width, height, roles, z=1):
    return {
        "$schema": SCHEMA, "name": name,
        "position": {"x": x, "y": y, "z": z, "width": width, "height": height},
        "visual": {"visualType": kind, "query": {"queryState": {
            role: {"projections": [projection(table, column) for table, column in columns]}
            for role, columns in roles.items()
        }}},
    }


def save_visual(page, value):
    path = ROOT / page / "visuals" / value["name"]
    path.mkdir(parents=True, exist_ok=True)
    (path / "visual.json").write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def save_page(page, label):
    path = ROOT / page
    path.mkdir(parents=True, exist_ok=True)
    (path / "page.json").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
        "name": page, "displayName": label, "displayOption": "FitToPage",
        "height": 1080, "width": 1920,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


overview = "visao_municipal_sp"
detail = "estabelecimentos_sp"
save_page(overview, "Visão municipal")
save_page(detail, "Estabelecimentos")

save_visual(overview, visual("mapa_municipios", "azureMap", 20, 70, 1200, 850, {
    "Category": [(MUN, "municipio")],
    "Size": [(MUN, "estabelecimentos")],
    "Tooltips": [(MUN, "acreditados")],
}))
save_visual(overview, visual("tabela_municipios", "tableEx", 1240, 70, 650, 850, {
    "Values": [(MUN, "municipio"), (MUN, "estabelecimentos"), (MUN, "acreditados")],
}))

save_visual(detail, visual("filtro_municipio", "slicer", 20, 70, 470, 120, {
    "Values": [(EST, "municipio")],
}))
save_visual(detail, visual("mapa_estabelecimentos", "azureMap", 510, 70, 1380, 660, {
    "Category": [(EST, "cnes")],
    "Y": [(EST, "latitude_mapa")],
    "X": [(EST, "longitude_mapa")],
    "Series": [(EST, "situacao_ona")],
    "Tooltips": [(EST, "nome_fantasia"), (EST, "endereco"),
                 (EST, "tipo_unidade"), (EST, "servicos_ona"), (EST, "cnes")],
}))
save_visual(detail, visual("lista_estabelecimentos", "tableEx", 20, 210, 470, 760, {
    "Values": [(EST, "cnes"), (EST, "nome_fantasia"), (EST, "situacao_ona")],
}))
save_visual(detail, visual("ficha_unidade", "tableEx", 510, 750, 650, 220, {
    "Values": [(EST, "nome_fantasia"), (EST, "endereco"), (EST, "tipo_unidade"),
               (EST, "servicos_ona")],
}))
save_visual(detail, visual("ficha_servicos", "tableEx", 1180, 750, 710, 220, {
    "Values": [(SERV, "tipo_servico"), (SERV, "certificacao"),
               (SERV, "qualificacao"), (SERV, "validade")],
}))

(ROOT / "pages.json").write_text(json.dumps({
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
    "pageOrder": [overview, detail], "activePageName": overview,
}, indent=2), encoding="utf-8")
print("Criadas as páginas Visão municipal e Estabelecimentos.")
