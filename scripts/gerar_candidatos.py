"""Gera uma planilha de revisão dos vínculos ONA–CNES por CNPJ."""

import csv
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def normalize(value):
    letters = unicodedata.normalize("NFKD", value.upper())
    letters = "".join(letter for letter in letters if not unicodedata.combining(letter))
    return re.sub(r"[^A-Z0-9]+", " ", letters).strip()


with (DATA_DIR / "cnes_estabelecimentos_sp.csv").open(encoding="utf-8-sig", newline="") as source:
    cnes_rows = list(csv.DictReader(source, delimiter=";"))
by_cnpj = defaultdict(list)
for row in cnes_rows:
    if row["CNPJ"]:
        by_cnpj[row["CNPJ"]].append(row)

with (DATA_DIR / "mapa_acreditacao.csv").open(encoding="utf-8-sig", newline="") as source:
    ona_rows = list(csv.DictReader(source, delimiter=";"))

fields = [
    "ona_id", "cnpj", "nome_ona", "cidade_ona", "servico_ona", "validade_ona",
    "cnes_candidato", "nome_cnes", "municipio_cnes", "tipo_cnes",
    "municipio_igual", "nome_compativel", "vigente_2026_12_05", "situacao_revisao", "evidencia",
]
with (DATA_DIR / "revisao_vinculos_ona_cnes.csv").open("w", encoding="utf-8-sig", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=fields, delimiter=";")
    writer.writeheader()
    for ona_id, ona in enumerate(ona_rows, 1):
        candidates = by_cnpj[ona["CNPJ"]] or [None]
        try:
            valid = datetime.strptime(ona["Validade"], "%d/%m/%Y").date() >= date(2026, 12, 5)
        except ValueError:
            valid = False
        for candidate in candidates:
            city_match = candidate is not None and normalize(ona["Cidade"]) == normalize(candidate["MUNICIPIO"])
            name_match = False
            if candidate is not None:
                ona_names = [normalize(ona["Nome"]), normalize(ona["Razão Social"])]
                cnes_names = [normalize(candidate["NOME_FANTASIA"]), normalize(candidate["NOME_EMPRESARIAL"])]
                name_match = any(left and right and (left in right or right in left)
                                 for left in ona_names for right in cnes_names)
            writer.writerow({
                "ona_id": ona_id,
                "cnpj": ona["CNPJ"],
                "nome_ona": ona["Nome"],
                "cidade_ona": ona["Cidade"],
                "servico_ona": ona["Tipo de serviço"],
                "validade_ona": ona["Validade"],
                "cnes_candidato": candidate["CNES"] if candidate else "",
                "nome_cnes": candidate["NOME_FANTASIA"] if candidate else "",
                "municipio_cnes": candidate["MUNICIPIO"] if candidate else "",
                "tipo_cnes": candidate["TIPO_UNIDADE"] if candidate else "",
                "municipio_igual": "sim" if city_match else "nao",
                "nome_compativel": "sim" if name_match else "nao",
                "vigente_2026_12_05": "sim" if valid else "nao",
                "situacao_revisao": "pendente",
                "evidencia": "",
            })
print(f"Gerados {len(ona_rows)} registros ONA para revisão.")
