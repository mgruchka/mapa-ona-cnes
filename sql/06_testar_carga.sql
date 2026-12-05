\set ON_ERROR_STOP on
BEGIN;

CREATE TEMP TABLE teste_cnes (LIKE cnes_estabelecimentos_sp INCLUDING ALL);
CREATE TEMP TABLE teste_ona (LIKE mapa_acreditacao INCLUDING ALL);

\copy teste_cnes (competencia, uf, ibge, municipio, cnes, nome_fantasia, nome_empresarial, cnpj, cnpj_mantenedora, gestao, tipo_unidade, nova_classificacao_estabelecimentos, natureza_juridica, grupo_nat_jur, logradouro, numero, complemento, cep, telefone, email, latitude, longitude, status) FROM 'data/cnes_estabelecimentos_sp.csv' WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8');
\copy teste_ona (nome, razao_social, cnpj, cidade, uf, certificacao, qualificacao, tipo_servico, tipo_gestao, validade) FROM 'data/mapa_acreditacao.csv' WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8');

SELECT 'cnes_csv' AS fonte, count(*) AS registros FROM teste_cnes
UNION ALL SELECT 'ona_csv', count(*) FROM teste_ona
UNION ALL SELECT 'cnes_banco', count(*) FROM cnes_estabelecimentos_sp
UNION ALL SELECT 'ona_banco', count(*) FROM mapa_acreditacao;

DO $$
BEGIN
    IF (SELECT count(*) FROM teste_cnes) <> 116493 THEN
        RAISE EXCEPTION 'Contagem CNES inesperada no CSV';
    END IF;
    IF (SELECT count(*) FROM teste_ona) <> 861 THEN
        RAISE EXCEPTION 'Contagem ONA inesperada no CSV';
    END IF;
END $$;

ROLLBACK;
