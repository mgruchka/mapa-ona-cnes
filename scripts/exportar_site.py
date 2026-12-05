"""Gera os arquivos públicos do painel a partir dos CSVs revisados."""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import unicodedata

from validar_geografia import contains_geometry, distance_to_geometry_km, municipal_geometries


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


def normalize(text):
    return "".join(char for char in unicodedata.normalize("NFKD", text.upper())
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
service_names = sorted({item["servico"] for items in services.values() for item in items})


def service_category(label):
    name = normalize(label)
    terms = (
        ("ATENCAO PRIMARIA", "aps"), ("HOSPITAL DIA", "hospital"),
        ("PRE HOSPITALAR", "prehospitalar"), ("PRE-HOSPITALAR", "prehospitalar"),
        ("HOSPITALAR", "hospital"), ("AMBULATOR", "ambulatorio"),
        ("LABORATOR", "laboratorio"), ("DIAGNOSTICO POR IMAGEM", "imagem"),
        ("PRONTO ATENDIMENTO", "pronto"), ("ATENCAO DOMICILIAR", "domiciliar"),
        ("ONCOLOG", "oncologia"), ("OFTALMOLOG", "oftalmologia"),
        ("HEMOTERAP", "hemoterapia"), ("HIPERBARIC", "hiperbarica"),
        ("ANATOMIA PATOLOGICA", "patologia"), ("TELESSAUDE", "telessaude"),
        ("ODONTOLOG", "odontologia"), ("SAUDE MENTAL", "mental"),
        ("IMUNIZ", "imunizacao"), ("ILPI", "ilpi"),
        ("LONGA PERMANENCIA", "ilpi"), ("HIGIENIZ", "higienizacao"),
        ("NUTRICAO", "nutricao"), ("DIETOTERAP", "nutricao"),
        ("MANIPULACAO", "manipulacao"), ("PROCESSAMENTO DE ROUP", "roupas"),
        ("PROCESSAMENTO DE PRODUTOS", "esterilizacao"),
        ("ENDOSCOP", "endoscopia"),
    )
    return next((category for term, category in terms if term in name), name)


def cnes_categories(row):
    classification = row["NOVA_CLASSIFICACAO_ESTABELECIMENTOS"].split(" - ", 1)[0]
    unit_type = row["TIPO_UNIDADE"].split(" - ", 1)[0]
    categories = set({
        "001": {"aps"}, "006": {"hospital"}, "007": {"hospital"},
        "008": {"pronto"}, "009": {"manipulacao"},
        "010": {"hemoterapia"}, "011": {"telessaude"},
        "012": {"domiciliar"}, "014": {"ilpi"},
        "015": {"ambulatorio"}, "016": {"ambulatorio"},
        "017": {"mental"}, "018": {"laboratorio", "imagem"},
        "019": {"ambulatorio"}, "022": {"laboratorio"},
        "025": {"imunizacao"}, "026": {"hospital"},
    }.get(classification, set()))
    categories.update({"42": {"prehospitalar"}, "69": {"hemoterapia"},
                       "75": {"telessaude"}}.get(unit_type, set()))
    name = normalized_name(row)
    for term, category in (("ONCOLOG", "oncologia"), ("OFTALMOLOG", "oftalmologia"),
                           ("ODONTO", "odontologia"), ("DENT", "odontologia"),
                           ("HEMOTERAP", "hemoterapia"), ("HIPERBAR", "hiperbarica"),
                           ("PATOLOG", "patologia"), ("ENDOSCOP", "endoscopia"),
                           ("NUTRIC", "nutricao"), ("DIETOTERAP", "nutricao"),
                           ("HIGIENIZ", "higienizacao"), ("MANIPUL", "manipulacao"),
                           ("LAVAND", "roupas"), ("ESTERILIZ", "esterilizacao")):
        if term in name:
            categories.add(category)
    return categories


service_categories = {name: service_category(name) for name in service_names}


def coordinate(row):
    try:
        latitude = float(row["LATITUDE"])
        longitude = float(row["LONGITUDE"])
    except ValueError:
        return None
    if -25.4 <= latitude <= -19.7 and -53.2 <= longitude <= -44.1:
        return [round(longitude, 6), round(latitude, 6)]
    return None


def address_key(row):
    number = row["NUMERO"].strip().upper()
    if not row["CEP"] or not row["LOGRADOURO"] or number in {"", "0", "S/N", "SN", "S N"}:
        return None
    return (row["IBGE"], row["CEP"], row["LOGRADOURO"].strip().upper(), number)


geometries = municipal_geometries()
trusted_addresses = defaultdict(list)
for row in cnes:
    point = coordinate(row)
    key = address_key(row)
    if point and key and contains_geometry(geometries[row["IBGE"]], *point):
        trusted_addresses[key].append(point)


def validated_coordinate(row):
    point = coordinate(row)
    if point is None:
        return None, "sem_coordenadas", None
    geometry = geometries[row["IBGE"]]
    if contains_geometry(geometry, *point):
        return point, None, None
    distance = distance_to_geometry_km(geometry, *point)
    if distance < 2:
        return point, None, None
    key = address_key(row)
    references = trusted_addresses.get(key, []) if key else []
    if references:
        longitude = sorted(ref[0] for ref in references)[len(references) // 2]
        latitude = sorted(ref[1] for ref in references)[len(references) // 2]
        if all(abs(ref[0] - longitude) < 0.005 and abs(ref[1] - latitude) < 0.005
               for ref in references):
            return [longitude, latitude], "corrigido_mesmo_endereco", distance
    return None, "fora_do_municipio", distance


municipalities = defaultdict(list)
coordinate_review = []
for row in cnes:
    address = ", ".join(part for part in [row["LOGRADOURO"], row["NUMERO"]] if part)
    categories = cnes_categories(row)
    position, position_status, distance = validated_coordinate(row)
    if position_status:
        coordinate_review.append({
            "cnes": row["CNES"], "municipio": row["MUNICIPIO"],
            "endereco": address, "cep": row["CEP"],
            "status": position_status,
            "distancia_municipio_km": "" if distance is None else round(distance, 1),
            "latitude_original": row["LATITUDE"], "longitude_original": row["LONGITUDE"],
            "latitude_mapa": "" if position is None else position[1],
            "longitude_mapa": "" if position is None else position[0],
        })
    municipalities[row["MUNICIPIO"]].append({
        "cnes": row["CNES"],
        "nome": row["NOME_FANTASIA"],
        "tipo": row["TIPO_UNIDADE"],
        "endereco": address,
        "cep": row["CEP"],
        "coordenadas": position,
        "servicos": services[row["CNES"]],
        "compativeis": [name for name in service_names
                        if service_categories[name] in categories],
    })


index = []
state_establishments = []
for municipality, establishments in sorted(municipalities.items()):
    state_establishments.extend({**row, "municipio": municipality}
                                for row in establishments)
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
(OUTPUT / "estado_todos.json").write_text(
    json.dumps(state_establishments, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
)
with (DATA_DIR / "cnes_mapa.csv").open("w", encoding="utf-8", newline="") as output:
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["cnes", "latitude_mapa", "longitude_mapa"])
    for row in state_establishments:
        point = row["coordenadas"]
        writer.writerow([row["cnes"], "" if point is None else point[1],
                         "" if point is None else point[0]])
with (DATA_DIR / "revisao_coordenadas.csv").open("w", encoding="utf-8-sig", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=list(coordinate_review[0]), delimiter=";")
    writer.writeheader()
    writer.writerows(coordinate_review)
print(f"{len(index)} municipios, {len(cnes)} estabelecimentos, "
      f"{sum(bool(services[row['CNES']]) for row in cnes)} unidades acreditadas, "
      f"{sum(row['status'] == 'corrigido_mesmo_endereco' for row in coordinate_review)} pontos corrigidos, "
      f"{sum(row['status'] == 'fora_do_municipio' for row in coordinate_review)} pontos omitidos")
