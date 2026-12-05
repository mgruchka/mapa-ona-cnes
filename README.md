# Painel público ONA × CNES em São Paulo

O site em `webapp/` mostra os estabelecimentos CNES ativos em SP na competência 202609 e os vínculos ONA confirmados e vigentes em 05/12/2026. A visão estadual mostra todas as unidades do recorte CNES, permite navegar pelos grupos com zoom e filtrar vínculos ONA ou tipo de serviço. A seleção de um município mantém as mesmas ferramentas. As unidades sem coordenada confiável continuam acessíveis na lista e na busca.

O filtro de tipo usa os nomes de serviço da base ONA. Para unidades sem vínculo, a compatibilidade é estimada pela classificação CNES, pelo tipo de unidade e por termos no nome. Ela ajuda a localizar possíveis prestadores desse serviço e não representa acreditação ou comprovação de que o serviço é oferecido. A visão estadual carrega `webapp/data/estado_todos.json`, gerado pelo exportador.

Até o zoom 14, todos os marcadores aparecem como círculos azuis de agrupamento, inclusive grupos de uma unidade. A partir desse zoom, aparecem os pontos individuais cinza e verde.

## Validação das coordenadas

O exportador compara cada ponto com o polígono do município informado no CNES, usando a [malha municipal 2024 do IBGE](https://servicodados.ibge.gov.br/api/v3/malhas/estados/35?formato=application/vnd.geo%2Bjson&qualidade=minima&intrarregiao=municipio), salva em `data/malha_sp_ibge.geojson`. Pontos fora do polígono por menos de 2 km permanecem devido à resolução da malha e às divisas municipais. Quando a distância é maior, o ponto só é corrigido se outra unidade no mesmo município, CEP, logradouro e número tiver coordenadas dentro do polígono e as referências concordarem entre si. Os demais pontos ficam sem marcador preciso. O relatório `data/revisao_coordenadas.csv` registra as correções e omissões para revisão manual. Os CSVs originais não são alterados.

Na versão `v3`, arraste as divisórias entre filtros, mapa e informações para ajustar as larguras. As divisórias também respondem às setas do teclado quando recebem foco. O botão **Tela cheia** expande o mapa; pressione Esc ou use o mesmo botão para voltar.

## Atualizar os dados do site

Na raiz do projeto, execute:

```powershell
python scripts/transformar_csv.py
python scripts/vincular_ona_cnes.py
python scripts/preparar_revisao.py
python scripts/resolver_pendentes.py
python scripts/exportar_site.py
```

O exportador lê `data/vinculos_ona_cnes_revisados.csv` quando disponível e inclui somente linhas com `status=confirmado`. Os arquivos em `webapp/data/` contêm apenas nome, tipo, endereço, CEP, coordenadas e serviços vinculados. O site não se conecta ao PostgreSQL nem contém sua senha. Os arquivos CSV e XLSX em `data/` são versionados com Git LFS; instale o Git LFS antes de clonar para receber os arquivos completos.

Na versão `v2`, o mapa exclui categorias CNES de gestão, regulação, vigilância, prevenção sem atendimento direto, laboratório de prótese dentária e verificação de óbito. Farmácias ficam somente quando o nome fantasia ou empresarial contém `manipul`, indicando manipulação. Centrais de abastecimento ficam somente quando o nome indica esterilização ou processamento de produtos ou roupas. Nomes de serviços de nutrição, dietoterapia e engenharia clínica também são preservados. **Toda unidade com vínculo ONA confirmado permanece no mapa**, independentemente da categoria CNES. A seleção usa `NOVA_CLASSIFICACAO_ESTABELECIMENTOS`, `TIPO_UNIDADE` e o nome no exportador. Os demais serviços permanecem no mapa, inclusive atenção primária, ambulatórios, hospitais, laboratórios, imunização, saúde mental e serviços de apoio, previstos pela [ONA para OPSS e Selo de Qualificação](https://ona.org.br/jornadas/acreditacao/sobre) e pelo [Manual OPSS 2026](https://ona.org.br/loja/produto/manual-para-organizacoes-prestadoras-de-servicos-de-saude-versao-2026-). O cadastro CNES serve para filtrar o mapa e não atesta a elegibilidade individual de cada estabelecimento.

Para testar novamente a importação dos CSVs no PostgreSQL sem alterar as tabelas existentes, execute na raiz do projeto:

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -W -h 127.0.0.1 -U postgres -d ona_cnes -f sql/06_testar_carga.sql
```

O teste carrega os arquivos em tabelas temporárias, verifica as contagens e termina com `ROLLBACK`. O script `sql/02_carga.sql` impede uma nova carga completa enquanto houver vínculos revisados no banco.

Para alinhar o Power BI ao recorte e às coordenadas validadas do site, execute após `python scripts/exportar_site.py`:

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -W -h 127.0.0.1 -U postgres -d ona_cnes -f sql/07_sincronizar_mapa.sql
```

Esse script importa `data/cnes_mapa.csv` para a tabela derivada `cnes_mapa` e atualiza as views `bi_estabelecimentos` e `bi_municipios`. As tabelas originais CNES, ONA e de vínculos permanecem como fonte. O projeto Power BI continua conectado às mesmas views do PostgreSQL e deve ser atualizado no Power BI Desktop após a carga.

A resolução automática dos pendentes exige município igual e `similaridade_nome >= 0,70`. Entre candidatos elegíveis, escolhe o maior escore. Empates no maior escore e casos sem candidato elegível permanecem pendentes. A similaridade é calculada entre o nome ONA e o nome fantasia CNES. O pareamento por nome pode associar CNPJs diferentes; a regra e suas limitações devem acompanhar qualquer apresentação dos números.

## Revisar vínculos pendentes

`python scripts/preparar_revisao.py` cria `data/revisao_pendentes.csv`, com até três candidatos por registro ONA. Abra o CSV no Excel usando **Dados → De Texto/CSV**, delimitador `;` e tipos de CNES/CNPJ como **Texto**, para preservar zeros iniciais. Filtre `motivo_pendencia` e examine `nome_ona`, `cidade_ona`, `cnpj_ona`, `servico_ona` contra nome, município, CNPJ, tipo e endereço do CNES.

Para uma revisão manual futura, escreva `confirmar` na coluna `decisao` de uma única linha para aquele `ona_id` e registre na coluna `evidencia` a fonte que identifica a unidade e o serviço. Use `ambiguo` quando dois ou mais candidatos continuarem possíveis. Use `sem_vinculo` quando a pesquisa não sustentar uma correspondência. Deixe as demais linhas do mesmo `ona_id` sem decisão. Se nenhum candidato for adequado, pesquise a unidade no CNES, preencha `cnes_sugerido` e os dados da unidade na linha do registro ONA antes de marcar `confirmar`.

Salve como CSV UTF-8 delimitado por `;` em `data/revisao_pendentes.csv` e execute `python scripts/aplicar_revisao.py`. O script rejeita decisões duplicadas, evidência vazia e CNES inexistente. Ele gera `data/vinculos_ona_cnes_revisados.csv`. Depois execute `python scripts/exportar_site.py` para atualizar o painel. Para sincronizar o PostgreSQL, execute `sql/05_revisoes.sql` com `psql` a partir da raiz do repositório após gerar o CSV revisado.

## Testar localmente

```powershell
python -m http.server 8765 --directory webapp
```

Abra `http://localhost:8765/`. Para testar a maior cidade diretamente, abra `http://localhost:8765/?municipio=SAO%20PAULO`.

## Publicar no GitHub Pages

Este repositório usa o workflow `.github/workflows/pages.yml` para publicar somente `webapp/`. Em **Settings → Pages**, selecione **GitHub Actions** como fonte. Um push para `main` enviará o site para o endereço exibido pelo GitHub. Os CSVs e XLSX em `data/` são versionados com Git LFS e ficarão disponíveis no repositório. Os dados do painel em `webapp/data/` serão públicos.

O mapa usa MapLibre GL JS incluído em `webapp/vendor/` e mosaicos do OpenStreetMap. Preserve a atribuição exibida no mapa. Para uma apresentação, abra o link publicado antes e confirme que os mosaicos carregam.

O projeto Power BI em `powerbi/` permanece disponível para edição local.
