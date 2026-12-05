"""Aplica decisões da planilha de pendências aos vínculos ONA–CNES."""

import csv
from collections import defaultdict
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter=";"))


review = read_csv(DATA_DIR / "revisao_pendentes.csv")
reviewed_path = DATA_DIR / "vinculos_ona_cnes_revisados.csv"
links = read_csv(reviewed_path if reviewed_path.exists()
                 else DATA_DIR / "vinculos_ona_cnes_propostos.csv")
known_cnes = {row["CNES"] for row in read_csv(DATA_DIR / "cnes_estabelecimentos_sp.csv")}
decisions = defaultdict(list)
valid_actions = {"confirmar", "sem_vinculo", "ambiguo"}
for line, row in enumerate(review, 2):
    action = row["decisao"].strip().lower()
    if not action:
        continue
    if action not in valid_actions:
        raise ValueError(f"Linha {line}: decisão inválida: {action}")
    if not row["evidencia"].strip():
        raise ValueError(f"Linha {line}: informe a evidência da decisão")
    if action == "confirmar" and row["cnes_sugerido"] not in known_cnes:
        raise ValueError(f"Linha {line}: código CNES desconhecido")
    decisions[row["ona_id"]].append((action, row))

for ona_id, entries in decisions.items():
    if len(entries) != 1:
        raise ValueError(f"ONA {ona_id}: marque uma única decisão")

for link in links:
    entries = decisions.get(link["ona_id"])
    if not entries:
        continue
    action, row = entries[0]
    link["status"] = "confirmado" if action == "confirmar" else action
    link["cnes"] = row["cnes_sugerido"] if action == "confirmar" else ""
    if action == "confirmar":
        link["nome_cnes"] = row["nome_cnes"]
        link["municipio_cnes"] = row["municipio_cnes"]
        link["cnpj_cnes"] = row["cnpj_cnes"]
        link["tipo_cnes"] = row["tipo_cnes"]
    link["motivo"] = row["evidencia"].strip()

output = reviewed_path
with output.open("w", encoding="utf-8-sig", newline="") as destination:
    writer = csv.DictWriter(destination, fieldnames=list(links[0]), delimiter=";")
    writer.writeheader()
    writer.writerows(links)
print(f"Aplicadas {len(decisions)} decisões; "
      f"{sum(link['status'] == 'confirmado' for link in links)} registros ONA confirmados.")
