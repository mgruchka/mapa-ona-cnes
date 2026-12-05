"""Exporta a planilha ONA e filtra estabelecimentos ativos de SP do CNES."""

import argparse
import csv
import re
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree


SHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def rows_from_xlsx(path):
    with zipfile.ZipFile(path) as workbook:
        shared_strings = []
        if "xl/sharedStrings.xml" in workbook.namelist():
            with workbook.open("xl/sharedStrings.xml") as source:
                root = ElementTree.parse(source).getroot()
            shared_strings = ["".join(node.itertext()) for node in root.findall(f"{SHEET_NS}si")]

        with workbook.open("xl/worksheets/sheet1.xml") as source:
            for _, element in ElementTree.iterparse(source, events=("end",)):
                if element.tag != f"{SHEET_NS}row":
                    continue
                values = {}
                for cell in element.findall(f"{SHEET_NS}c"):
                    column = re.match(r"[A-Z]+", cell.attrib["r"]).group()
                    value = cell.find(f"{SHEET_NS}v")
                    if cell.attrib.get("t") == "inlineStr":
                        inline = cell.find(f"{SHEET_NS}is")
                        text = "".join(inline.itertext()) if inline is not None else ""
                    elif cell.attrib.get("t") == "s" and value is not None:
                        text = shared_strings[int(value.text)]
                    else:
                        text = value.text if value is not None else ""
                    values[column] = text or ""
                yield values
                element.clear()


def export_ona(source, destination):
    rows = rows_from_xlsx(source)
    header = next(rows)
    columns = list(header)
    names = [header[column] for column in columns]
    cnpj_column = columns[names.index("CNPJ")]
    count = 0
    invalid = 0
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output, delimiter=";")
        writer.writerow(names)
        for row in rows:
            raw = row.get(cnpj_column, "")
            digits = re.sub(r"\D", "", raw)
            if digits and len(digits) != 14:
                invalid += 1
            row[cnpj_column] = digits
            writer.writerow([row.get(column, "") for column in columns])
            count += 1
    return count, invalid


def export_cnes(source, destination):
    count = 0
    with source.open(encoding="utf-8-sig", newline="") as input_file:
        reader = csv.DictReader(input_file, delimiter=";")
        with destination.open("w", encoding="utf-8-sig", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=reader.fieldnames, delimiter=";")
            writer.writeheader()
            for row in reader:
                if row["UF"] == "SP" and row["STATUS"] == "ATIVO":
                    writer.writerow(row)
                    count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ona", type=Path, default=DATA_DIR / "mapa_acreditacao_2026-12-05_113731.xlsx")
    parser.add_argument("--cnes", type=Path, default=DATA_DIR / "cnes_estabelecimentos_cadastrados_set_2026.csv")
    parser.add_argument("--output-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=args.output_dir, suffix=".csv", delete=False) as ona_file:
        ona_path = Path(ona_file.name)
    with tempfile.NamedTemporaryFile(dir=args.output_dir, suffix=".csv", delete=False) as cnes_file:
        cnes_path = Path(cnes_file.name)
    try:
        ona_count, invalid = export_ona(args.ona, ona_path)
        cnes_count = export_cnes(args.cnes, cnes_path)
        ona_path.replace(args.output_dir / "mapa_acreditacao.csv")
        cnes_path.replace(args.output_dir / "cnes_estabelecimentos_sp.csv")
    finally:
        ona_path.unlink(missing_ok=True)
        cnes_path.unlink(missing_ok=True)
    print(f"ONA: {ona_count} registros, {invalid} CNPJs com comprimento inesperado")
    print(f"CNES SP ativo: {cnes_count} estabelecimentos")


if __name__ == "__main__":
    main()
