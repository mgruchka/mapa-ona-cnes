"""Sugere candidatos CNES para os registros ONA ainda pendentes."""

import csv
import difflib
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def normalize(value):
    value = unicodedata.normalize("NFKD", value.upper())
    value = "".join(character for character in value if not unicodedata.combining(character))
    return re.sub(r"[^A-Z0-9]+", " ", value).strip()


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter=";"))


cnes = read_csv(DATA_DIR / "cnes_estabelecimentos_sp.csv")
pending = [row for row in read_csv(DATA_DIR / "vinculos_ona_cnes_propostos.csv") if row["status"] == "pendente"]
by_cnes = {row["CNES"]: row for row in cnes}
by_city = defaultdict(list)
tokens = defaultdict(lambda: defaultdict(set))
for row in cnes:
    city = normalize(row["MUNICIPIO"])
    by_city[city].append(row)
    for token in set(normalize(row["NOME_FANTASIA"]).split()):
        if len(token) >= 3:
            tokens[city][token].add(row["CNES"])


fields = ["ona_id", "nome_ona", "cidade_ona", "cnpj_ona", "servico_ona", "motivo_pendencia",
          "ordem", "cnes_sugerido", "nome_cnes", "municipio_cnes", "cnpj_cnes",
          "cnpj_mantenedora", "tipo_cnes", "endereco_cnes", "similaridade_nome",
          "cnpj_igual", "municipio_igual", "decisao", "evidencia"]
with (DATA_DIR / "revisao_pendentes.csv").open("w", encoding="utf-8-sig", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=fields, delimiter=";")
    writer.writeheader()
    for ona in pending:
        city = normalize(ona["cidade_ona"])
        name = normalize(ona["nome_ona"])
        word_set = {token for token in name.split() if len(token) >= 3}
        frequencies = Counter({token: len(tokens[city][token]) for token in word_set})
        rare_words = [word for word, _ in sorted(frequencies.items(), key=lambda item: item[1]) if frequencies[word]]
        ids = set()
        for token in rare_words[:4]:
            ids.update(tokens[city][token])
        if ona["cnes"]:
            ids.add(ona["cnes"])
        candidates = []
        for cnes_id in ids:
            row = by_cnes[cnes_id]
            other = normalize(row["NOME_FANTASIA"])
            score = difflib.SequenceMatcher(None, name, other).ratio()
            if cnes_id != ona["cnes"] and score < 0.45:
                continue
            candidates.append((cnes_id == ona["cnes"], score, row))
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        for rank, (_, score, row) in enumerate(candidates[:3], 1):
            writer.writerow({
                "ona_id": ona["ona_id"], "nome_ona": ona["nome_ona"],
                "cidade_ona": ona["cidade_ona"], "cnpj_ona": ona["cnpj_ona"],
                "servico_ona": ona["servico_ona"], "motivo_pendencia": ona["motivo"],
                "ordem": rank, "cnes_sugerido": row["CNES"],
                "nome_cnes": row["NOME_FANTASIA"], "municipio_cnes": row["MUNICIPIO"],
                "cnpj_cnes": row["CNPJ"], "cnpj_mantenedora": row["CNPJ_MANTENEDORA"],
                "tipo_cnes": row["TIPO_UNIDADE"],
                "endereco_cnes": ", ".join(part for part in [row["LOGRADOURO"], row["NUMERO"]] if part),
                "similaridade_nome": f"{score:.6f}",
                "cnpj_igual": "sim" if ona["cnpj_ona"] == row["CNPJ"] else "nao",
                "municipio_igual": "sim" if city == normalize(row["MUNICIPIO"]) else "nao",
                "decisao": "", "evidencia": "",
            })
        if not candidates:
            writer.writerow({
                "ona_id": ona["ona_id"], "nome_ona": ona["nome_ona"],
                "cidade_ona": ona["cidade_ona"], "cnpj_ona": ona["cnpj_ona"],
                "servico_ona": ona["servico_ona"], "motivo_pendencia": ona["motivo"],
                "decisao": "", "evidencia": "",
            })
print(f"Preparados {len(pending)} registros ONA pendentes para revisao.")
