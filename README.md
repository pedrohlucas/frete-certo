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
- [ ] Simulador: operação (viagens, abastecimentos, manutenções)
- [x] Pipeline: extração dos preços de diesel da ANP
- [ ] Pipeline: validação, transformação e carga
- [ ] Banco de dados
- [ ] Análises em SQL
- [ ] Dashboard e site

## Documentação

- [Definição do problema](docs/definicao-do-problema.md)
- [Arquitetura e decisões técnicas](docs/arquitetura.md)
- [Modelo de dados e regras de negócio](docs/modelo-de-dados.md)

## Estrutura

```
frota/
├── simulador/   gera os dados da operação (viagens, abastecimentos, manutenções)
├── pipeline/    extrai, valida, transforma e carrega os dados
├── negocio/     regras de negócio (frete, margem, indicadores)
└── app/         site em Streamlit
tests/           testes automáticos (pytest)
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

Para gerar os dados simulados (salvos em `data/raw/`):

```powershell
python -m frota.simulador
```

Para extrair os preços de diesel da ANP: baixe os arquivos mensais de diesel
na [Série Histórica de Preços de Combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis)
(o site não permite download automático), coloque-os em `data/raw/anp/` e rode:

```powershell
python -m frota.pipeline.extrair_anp
```
