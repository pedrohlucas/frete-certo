# Arquitetura

## Visão geral
Fontes (ANP + simulador) → Pipeline Python (extrair, validar, transformar, carregar)
→ PostgreSQL (raw → staging → analytics) → Lógica de negócio (módulo Python)
→ Site (Streamlit) e Power BI

## Decisões
| Decisão | Escolha | Alternativas consideradas | Motivo |
|---|---|---|---|
| Linguagem | Python | — | Linguagem Padrão do Mercado para Engenharia de Dados, nela temos todas as bibliotecas que precisaremos (pandas, Streamlit, pytest) |
| Banco de dados | PostgreSQL | SQLite, MySQL | PostgreSQL, por ser padrão em Engenharia de Dados, e pela organização das Camadas do Banco |
| Manipulação de dados | pandas | Polars | Pandas é uma biblioteca antiga porém robusta, nela temos funcionalidades que não temos no Polars, por mais nova e rápida que seja. |
| Site | Streamlit | FastAPI + React, Node + React | O Site é uma ferramenta interna do Projeto, não precisaremos dedicar tanto tempo nela, O Streamlit nos permite fazer tudo em Python. |
| Lógica de negócio | Módulo Python separado | Cálculos dentro das telas | Realizarmos o Cálculo dentro da tela nos deixa sujeito a divergências de Dados |
| Dados de operação | Simulador próprio, dados públicos | Faker | Simulador nos permite controlar nossos dados e inserir erros de propósito para testarmos nossa pipeline, Os dados públicos dão o realismo|