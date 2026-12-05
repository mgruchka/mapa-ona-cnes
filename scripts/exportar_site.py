"""Gera os arquivos públicos do painel a partir dos CSVs revisados."""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT = ROOT / "webapp/data"
OUTPUT.mkdir(parents=True, exist_ok=True)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter=";"))


ona = read_csv(DATA_DIR / "mapa_acreditacao.csv")
links_path = DATA_DIR / "vinculos_ona_cnes_revisados.csv"
links = read_csv(links_path if links_path.exists() else DATA_DIR / "vinculos_ona_cnes_propostos.csv")
cnes = read_csv(DATA_DIR / "cnes_estabelecimentos_sp.csv")
# Classes administrativas ou sem prestação direta de serviços de saúde ao paciente.
EXCLUDED_CLASSES = {"002", "003", "005", "013", "020", "021", "024"}
EXCLUDED_TYPES = {"50", "60", "68", "74", "81", "82", "83"}


def normalized_name(row):
    name = f"{row['NOME_FANTASIA']} {row['NOME_EMPRESARIAL']}".upper()
    return "".join(char for char in unicodedata.normalize("NFKD", name)
                   if not unicodedata.combining(char))


def eligible_for_map(row):
    classification = row["NOVA_CLASSIFICACAO_ESTABELECIMENTOS"].split(" - ", 1)[0]
    unit_type = row["TIPO_UNIDADE"].split(" - ", 1)[0]
    name = normalized_name(row)
    if classification == "009" or unit_type == "43":
        return "MANIPUL" in name
    if classification == "004" or unit_type == "84":
        return any(term in name for term in ("ESTERILIZ", "PROCESSAMENTO DE PRODUTOS",
                                             "LAVANDERIA", "PROCESSAMENTO DE ROUPA"))
    if any(term in name for term in ("DIETOTERAP", "NUTRICION", "ENGENHARIA CLINICA",
                                      "ESTERILIZ", "LAVANDERIA", "PROCESSAMENTO DE PRODUTOS",
                                      "PROCESSAMENTO DE ROUPA")):
        return True
    return classification not in EXCLUDED_CLASSES and unit_type not in EXCLUDED_TYPES


services = defaultdict(list)
for link in links:
    if link["status"] != "confirmado":
        continue
    record = ona[int(link["ona_id"]) - 1]
    services[link["cnes"]].append({
        "servico": record["Tipo de serviço"].strip(),
        "qualificacao": record["Qualificação"].strip(),
        "certificacao": record["Certificação"].strip(),
        "validade": record["Validade"],
    })

cnes = [row for row in cnes if eligible_for_map(row) or services[row["CNES"]]]


def coordinate(row):
    try:
        latitude = float(row["LATITUDE"])
        longitude = float(row["LONGITUDE"])
    except ValueError:
        return None
    if -25.4 <= latitude <= -19.7 and -53.2 <= longitude <= -44.1:
        return [round(longitude, 6), round(latitude, 6)]
    return None


municipalities = defaultdict(list)
for row in cnes:
    address = ", ".join(part for part in [row["LOGRADOURO"], row["NUMERO"]] if part)
    municipalities[row["MUNICIPIO"]].append({
        "cnes": row["CNES"],
        "nome": row["NOME_FANTASIA"],
        "tipo": row["TIPO_UNIDADE"],
        "endereco": address,
        "cep": row["CEP"],
        "coordenadas": coordinate(row),
        "servicos": services[row["CNES"]],
    })


index = []
state_accredited = []
for municipality, establishments in sorted(municipalities.items()):
    state_accredited.extend({**row, "municipio": municipality}
                            for row in establishments if row["servicos"])
    file_name = hashlib.sha1(municipality.encode("utf-8")).hexdigest()[:12] + ".json"
    positioned = [row["coordenadas"] for row in establishments if row["coordenadas"]]
    center = [
        round(sum(point[0] for point in positioned) / len(positioned), 6),
        round(sum(point[1] for point in positioned) / len(positioned), 6),
    ] if positioned else None
    index.append({
        "municipio": municipality,
        "arquivo": file_name,
        "total": len(establishments),
        "acreditados": sum(bool(row["servicos"]) for row in establishments),
        "sem_coordenadas": len(establishments) - len(positioned),
        "centro": center,
    })
    (OUTPUT / file_name).write_text(
        json.dumps(establishments, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

(OUTPUT / "municipios.json").write_text(
    json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
(OUTPUT / "estado_ona.json").write_text(
    json.dumps(state_accredited, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
print(f"{len(index)} municipios, {len(cnes)} estabelecimentos, "
      f"{sum(bool(services[row['CNES']]) for row in cnes)} unidades acreditadas")
