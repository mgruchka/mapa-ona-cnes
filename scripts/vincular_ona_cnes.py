"""Produz vínculos conservadores entre registros ONA e unidades CNES."""

import csv
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def normalized(value):
    value = unicodedata.normalize("NFKD", value.upper())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^A-Z0-9]+", " ", value).strip()


def compatible(service, unit_type):
    service = normalized(service)
    unit_type = normalized(unit_type)
    rules = {
        "ATENCAO PRIMARIA": ("CENTRO DE SAUDE", "UNIDADE BASICA"),
        "HOSPITALARES": ("HOSPITAL GERAL", "HOSPITAL ESPECIALIZADO"),
        "HOSPITAL DIA": ("HOSPITAL DIA",),
        "LABORATORIAIS": ("LABORATORIO", "SADT ISOLADO"),
        "PRONTO ATENDIMENTO": ("PRONTO ATENDIMENTO", "PRONTO SOCORRO"),
    }
    for category, types in rules.items():
        if category in service:
            return any(unit in unit_type for unit in types)
    return None


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, delimiter=";"))


cnes_rows = read_csv(DATA_DIR / "cnes_estabelecimentos_sp.csv")
ona_rows = read_csv(DATA_DIR / "mapa_acreditacao.csv")
by_cnpj = defaultdict(list)
by_name_city = defaultdict(dict)
for row in cnes_rows:
    if row["CNPJ"]:
        by_cnpj[row["CNPJ"]].append(row)
    by_name_city[normalized(row["MUNICIPIO"]), normalized(row["NOME_FANTASIA"])][row["CNES"]] = row

fields = ["ona_id", "cnpj_ona", "nome_ona", "cidade_ona", "servico_ona", "validade_ona",
          "cnes", "nome_cnes", "municipio_cnes", "cnpj_cnes", "tipo_cnes",
          "status", "motivo"]
with (DATA_DIR / "vinculos_ona_cnes_propostos.csv").open("w", encoding="utf-8-sig", newline="") as output:
    writer = csv.DictWriter(output, fieldnames=fields, delimiter=";")
    writer.writeheader()
    for ona_id, ona in enumerate(ona_rows, 1):
        cnpj_candidates = by_cnpj[ona["CNPJ"]]
        name_candidates = list(by_name_city[normalized(ona["Cidade"]), normalized(ona["Nome"])].values())
        candidate = None
        status = "pendente"
        reason = "sem candidato unico por CNPJ ou nome e municipio"
        if len(cnpj_candidates) == 1:
            candidate = cnpj_candidates[0]
            if normalized(ona["Cidade"]) != normalized(candidate["MUNICIPIO"]):
                reason = "CNPJ unico, municipio divergente"
            elif normalized(ona["Nome"]) != normalized(candidate["NOME_FANTASIA"]):
                reason = "CNPJ unico, nome da unidade divergente"
            else:
                reason = "CNPJ, municipio e nome da unidade iguais"
                status = "confirmado" if compatible(ona["Tipo de serviço"], candidate["TIPO_UNIDADE"]) is not False else "pendente"
                if status == "pendente":
                    reason = "CNPJ e nome iguais, tipo de servico divergente"
        elif not cnpj_candidates and len(name_candidates) == 1:
            candidate = name_candidates[0]
            if candidate["CNPJ"]:
                reason = "nome e municipio iguais, CNPJ diferente"
            else:
                reason = "nome e municipio iguais, CNPJ da unidade ausente"
                status = "confirmado" if compatible(ona["Tipo de serviço"], candidate["TIPO_UNIDADE"]) is not False else "pendente"
                if status == "pendente":
                    reason = "nome igual, CNPJ ausente, tipo de servico divergente"
        elif len(cnpj_candidates) > 1:
            reason = "CNPJ encontrado em mais de uma unidade"
        try:
            current = datetime.strptime(ona["Validade"], "%d/%m/%Y").date() >= date(2026, 12, 5)
        except ValueError:
            current = False
        if status == "confirmado" and not current:
            status, reason = "pendente", "validade ausente ou expirada"
        writer.writerow({
            "ona_id": ona_id, "cnpj_ona": ona["CNPJ"], "nome_ona": ona["Nome"],
            "cidade_ona": ona["Cidade"], "servico_ona": ona["Tipo de serviço"],
            "validade_ona": ona["Validade"], "cnes": candidate["CNES"] if candidate else "",
            "nome_cnes": candidate["NOME_FANTASIA"] if candidate else "",
            "municipio_cnes": candidate["MUNICIPIO"] if candidate else "",
            "cnpj_cnes": candidate["CNPJ"] if candidate else "",
            "tipo_cnes": candidate["TIPO_UNIDADE"] if candidate else "",
            "status": status, "motivo": reason,
        })
