CREATE OR REPLACE VIEW bi_estabelecimentos AS
WITH acreditacao AS (
    SELECT v.cnes,
           count(*) AS servicos_acreditados,
           string_agg(DISTINCT trim(o.tipo_servico), ' | ' ORDER BY trim(o.tipo_servico)) AS servicos_ona
    FROM vinculos_ona_cnes v
    JOIN mapa_acreditacao o ON o.id = v.ona_id
    WHERE v.status = 'confirmado'
      AND to_date(o.validade, 'DD/MM/YYYY') >= DATE '2026-12-05'
    GROUP BY v.cnes
)
SELECT c.cnes, c.competencia, c.cnpj, c.nome_fantasia, c.nome_empresarial,
       c.municipio, c.uf, c.tipo_unidade,
       concat_ws(', ', nullif(c.logradouro, ''), nullif(c.numero, '')) AS endereco,
       c.complemento, c.cep,
       concat_ws(', ', nullif(c.logradouro, ''), nullif(c.numero, ''),
                 nullif(c.municipio, ''), 'SP', 'Brasil') AS localizacao,
       CASE WHEN c.latitude ~ '^-?[0-9]+([.][0-9]+)?$'
                 AND c.longitude ~ '^-?[0-9]+([.][0-9]+)?$'
                 AND c.latitude::numeric BETWEEN -25.4 AND -19.7
                 AND c.longitude::numeric BETWEEN -53.2 AND -44.1
            THEN c.latitude::double precision END AS latitude_mapa,
       CASE WHEN c.latitude ~ '^-?[0-9]+([.][0-9]+)?$'
                 AND c.longitude ~ '^-?[0-9]+([.][0-9]+)?$'
                 AND c.latitude::numeric BETWEEN -25.4 AND -19.7
                 AND c.longitude::numeric BETWEEN -53.2 AND -44.1
            THEN c.longitude::double precision END AS longitude_mapa,
       CASE WHEN a.cnes IS NULL THEN 'Sem vínculo ONA confirmado'
            ELSE 'Acreditação ONA identificada' END AS situacao_ona,
       COALESCE(a.servicos_acreditados, 0) AS servicos_acreditados,
       a.servicos_ona
FROM cnes_estabelecimentos_sp c
LEFT JOIN acreditacao a ON a.cnes = c.cnes;

CREATE OR REPLACE VIEW bi_servicos_ona AS
SELECT v.cnes, o.id AS ona_id, o.nome AS nome_ona, o.cidade AS cidade_ona,
       o.tipo_servico, o.certificacao, o.qualificacao,
       to_date(o.validade, 'DD/MM/YYYY') AS validade
FROM vinculos_ona_cnes v
JOIN mapa_acreditacao o ON o.id = v.ona_id
WHERE v.status = 'confirmado'
  AND to_date(o.validade, 'DD/MM/YYYY') >= DATE '2026-12-05';

CREATE OR REPLACE VIEW bi_municipios AS
SELECT municipio, count(*) AS estabelecimentos,
       count(*) FILTER (WHERE situacao_ona = 'Acreditação ONA identificada') AS acreditados
FROM bi_estabelecimentos
GROUP BY municipio;
