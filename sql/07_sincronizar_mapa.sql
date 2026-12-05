\set ON_ERROR_STOP on
BEGIN;
CREATE TABLE IF NOT EXISTS cnes_mapa (
    cnes text PRIMARY KEY REFERENCES cnes_estabelecimentos_sp(cnes),
    latitude_mapa double precision,
    longitude_mapa double precision
);
TRUNCATE cnes_mapa;
\copy cnes_mapa (cnes, latitude_mapa, longitude_mapa) FROM 'data/cnes_mapa.csv' WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'UTF8');
\i sql/04_views.sql
COMMIT;

SELECT count(*) AS estabelecimentos_mapa,
       count(*) FILTER (WHERE latitude_mapa IS NULL) AS sem_ponto_preciso,
       count(*) FILTER (WHERE situacao_ona = 'Acreditação ONA identificada') AS vinculados_ona
FROM bi_estabelecimentos;
