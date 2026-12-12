# Gestão de Frota

Sistema de gestão de frota para uma transportadora rodoviária B2B que leva
contêineres do Porto de Santos para clientes em São Paulo, Guarulhos e Campinas.

**Pergunta central:** o frete que cobramos cobre todos os nossos custos?

O projeto cobre o caminho completo do dado: simulador de dados da operação,
pipeline de extração, validação e carga, banco PostgreSQL, análises em SQL,
dashboard no Power BI e um site em Streamlit para o gerente de frota.

## Status

🚧 Em desenvolvimento.

- [x] Definição do problema e arquitetura
- [x] Ambiente de desenvolvimento
- [x] Regras de negócio (frete, margem, custo por km, consumo, rateio) com testes
- [x] Modelagem dos dados
- [x] Simulador: cadastros (rotas, caminhões, motoristas, clientes)
- [x] Simulador: operação (viagens, abastecimentos, manutenções), com erros e anomalias plantados
- [x] Pipeline: extração dos preços de diesel da ANP
- [x] Pipeline: validação e transformação, avaliado contra o gabarito
- [x] Banco de dados PostgreSQL (camadas raw e staging) e carga
- [x] Análises em SQL (camada analytics)
- [ ] Dashboard e site

## Documentação

- [Definição do problema](docs/definicao-do-problema.md)
- [Arquitetura e decisões técnicas](docs/arquitetura.md)
- [Modelo de dados e regras de negócio](docs/modelo-de-dados.md)
- [Simulador: arquivos gerados, erros e anomalias plantados](docs/simulador.md)
- [Pipeline: validação, tratamento dos erros e avaliação](docs/pipeline.md)
- [Banco de dados: instalação, carga e camadas](docs/banco.md)
- [Análises: visões da camada analytics e o que os dados mostram](docs/analises.md)

## Estrutura

```
frota/
├── simulador/   gera os dados da operação (viagens, abastecimentos, manutenções)
├── pipeline/    extrai, valida, transforma e carrega os dados
├── negocio/     regras de negócio (frete, margem, indicadores)
├── banco/       conexão e carga no PostgreSQL
└── app/         site em Streamlit
tests/           testes automáticos (pytest)
sql/             estrutura do banco e análises em SQL
docs/            documentação do projeto
```

## Como rodar

Requer Python 3.11 ou mais recente.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest
```

Para gerar os dados:

1. Baixe os arquivos mensais de diesel na [Série Histórica de Preços de Combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis)
   da ANP (o site não permite download automático) e coloque-os em `data/raw/anp/`.
2. Extraia os preços e rode o simulador:

```powershell
python -m frota.pipeline.extrair_anp
python -m frota.simulador
```

3. Trate os dados e compare com o gabarito:

```powershell
python -m frota.pipeline.processar
python -m frota.pipeline.avaliar
```

4. Carregue no PostgreSQL (precisa do `.env`, veja [docs/banco.md](docs/banco.md)):

```powershell
python -m frota.banco.carregar
```

Detalhes em [docs/simulador.md](docs/simulador.md), [docs/pipeline.md](docs/pipeline.md) e [docs/banco.md](docs/banco.md).
