CREATE TABLE IF NOT EXISTS cnes_estabelecimentos_sp (
    competencia text, uf text, ibge text, municipio text,
    cnes text PRIMARY KEY, nome_fantasia text, nome_empresarial text,
    cnpj text, cnpj_mantenedora text, gestao text, tipo_unidade text,
    nova_classificacao_estabelecimentos text, natureza_juridica text,
    grupo_nat_jur text, logradouro text, numero text, complemento text,
    cep text, telefone text, email text, latitude text, longitude text,
    status text
);

CREATE INDEX IF NOT EXISTS cnes_estabelecimentos_sp_cnpj_idx
    ON cnes_estabelecimentos_sp (cnpj);

CREATE TABLE IF NOT EXISTS cnes_mapa (
    cnes text PRIMARY KEY REFERENCES cnes_estabelecimentos_sp(cnes),
    latitude_mapa double precision,
    longitude_mapa double precision
);

CREATE TABLE IF NOT EXISTS mapa_acreditacao (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nome text, razao_social text, cnpj text, cidade text, uf text,
    certificacao text, qualificacao text, tipo_servico text,
    tipo_gestao text, validade text
);

CREATE INDEX IF NOT EXISTS mapa_acreditacao_cnpj_idx
    ON mapa_acreditacao (cnpj);

CREATE TABLE IF NOT EXISTS vinculos_ona_cnes (
    ona_id bigint PRIMARY KEY REFERENCES mapa_acreditacao(id),
    cnes text REFERENCES cnes_estabelecimentos_sp(cnes),
    status text NOT NULL CHECK (status IN ('confirmado', 'ambiguo', 'nao_localizado')),
    evidencia text,
    revisado_em timestamptz DEFAULT now(),
    CHECK ((status = 'confirmado' AND cnes IS NOT NULL)
        OR (status <> 'confirmado' AND cnes IS NULL))
);
