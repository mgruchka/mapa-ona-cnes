\set ON_ERROR_STOP on
BEGIN;
CREATE TEMP TABLE revisoes_importacao (
    ona_id bigint, cnpj_ona text, nome_ona text, cidade_ona text,
    servico_ona text, validade_ona text, cnes text, nome_cnes text,
    municipio_cnes text, cnpj_cnes text, tipo_cnes text,
    status text, motivo text
) ON COMMIT DROP;
\copy revisoes_importacao FROM 'data/vinculos_ona_cnes_revisados.csv' WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8');
DELETE FROM vinculos_ona_cnes v
WHERE NOT EXISTS (
    SELECT 1 FROM revisoes_importacao r
    WHERE r.ona_id = v.ona_id AND r.status = 'confirmado'
);
INSERT INTO vinculos_ona_cnes (ona_id, cnes, status, evidencia)
SELECT ona_id, cnes, 'confirmado', motivo
FROM revisoes_importacao WHERE status = 'confirmado'
ON CONFLICT (ona_id) DO UPDATE
SET cnes = EXCLUDED.cnes, status = EXCLUDED.status,
    evidencia = EXCLUDED.evidencia, revisado_em = now();
COMMIT;
SELECT count(*) AS registros_ona_confirmados,
       count(DISTINCT cnes) AS unidades_cnes_confirmadas
FROM vinculos_ona_cnes WHERE status = 'confirmado';
