\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM vinculos_ona_cnes) THEN
        RAISE EXCEPTION 'A carga base foi interrompida porque existem vinculos revisados. Preserve-os antes de substituir os dados.';
    END IF;
END $$;
TRUNCATE cnes_mapa, vinculos_ona_cnes, mapa_acreditacao, cnes_estabelecimentos_sp RESTART IDENTITY;
\copy cnes_estabelecimentos_sp (competencia, uf, ibge, municipio, cnes, nome_fantasia, nome_empresarial, cnpj, cnpj_mantenedora, gestao, tipo_unidade, nova_classificacao_estabelecimentos, natureza_juridica, grupo_nat_jur, logradouro, numero, complemento, cep, telefone, email, latitude, longitude, status) FROM 'data/cnes_estabelecimentos_sp.csv' WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8');
\copy mapa_acreditacao (nome, razao_social, cnpj, cidade, uf, certificacao, qualificacao, tipo_servico, tipo_gestao, validade) FROM 'data/mapa_acreditacao.csv' WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8');
COMMIT;
SELECT 'cnes' AS fonte, count(*) FROM cnes_estabelecimentos_sp
UNION ALL SELECT 'ona', count(*) FROM mapa_acreditacao;
