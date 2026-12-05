"""Resolve pendências ONA–CNES pela regra de município e similaridade aprovada."""

import csv
from collections import defaultdict
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter=";"))


links = read_csv(DATA_DIR / "vinculos_ona_cnes_propostos.csv")
suggestions = defaultdict(list)
for row in read_csv(DATA_DIR / "revisao_pendentes.csv"):
    if row["municipio_igual"] == "sim" and row["cnes_sugerido"]:
        score = float(row["similaridade_nome"])
        if score >= 0.70:
            suggestions[row["ona_id"]].append((score, row))

new_matches = 0
ties = 0
for link in links:
    if link["status"] == "confirmado":
        continue
    candidates = suggestions[link["ona_id"]]
    if not candidates:
        link["cnes"] = ""
        continue
    highest = max(score for score, _ in candidates)
    best = [row for score, row in candidates if score == highest]
    if len(best) != 1:
        ties += 1
        link["cnes"] = ""
        link["motivo"] = "Empate no maior escore de similaridade"
        continue
    selected = best[0]
    link.update({
        "cnes": selected["cnes_sugerido"],
        "nome_cnes": selected["nome_cnes"],
        "municipio_cnes": selected["municipio_cnes"],
        "cnpj_cnes": selected["cnpj_cnes"],
        "tipo_cnes": selected["tipo_cnes"],
        "status": "confirmado",
        "motivo": f"Regra automatica: municipio igual; similaridade do nome {highest:.2f}",
    })
    new_matches += 1

with (DATA_DIR / "vinculos_ona_cnes_revisados.csv").open("w", encoding="utf-8-sig", newline="") as destination:
    writer = csv.DictWriter(destination, fieldnames=list(links[0]), delimiter=";")
    writer.writeheader()
    writer.writerows(links)
print(f"Novos vinculos: {new_matches}; pendentes com empate: {ties}; "
      f"confirmados totais: {sum(link['status'] == 'confirmado' for link in links)}")
