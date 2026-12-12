# Banco de dados

PostgreSQL 18, instalado no Windows pelo instalador oficial (com o pgAdmin 4).
O banco do projeto se chama `frete_certo`.

## Configuração (uma vez só)

1. Instale o PostgreSQL e anote a senha do usuário `postgres`:

   ```powershell
   winget install --id PostgreSQL.PostgreSQL.18 --interactive
   ```

2. Copie o modelo de configuração e preencha `PGPASSWORD` com a sua senha:

   ```powershell
   Copy-Item .env.example .env
   ```

   O `.env` está no `.gitignore`: a senha nunca vai para o GitHub.

## Carga

Depois do simulador e do pipeline:

```powershell
python -m frota.banco.carregar
```

A carga cria o banco (se não existir), recria a estrutura de
[sql/01_estrutura.sql](../sql/01_estrutura.sql) e carrega tudo numa
**única transação**: se algo falhar, o banco fica como estava. Ela é
**idempotente**: rodar de novo dá o mesmo resultado.

## Camadas

| Schema | Conteúdo | Tipos |
|---|---|---|
| `raw` | Os arquivos de origem como chegaram, com os erros | Tudo texto |
| `staging` | Dados tratados pelo pipeline, com chaves e `CHECK`s; quarentena e relatório de problemas | Tipados |
| `analytics` | Visões de negócio (próxima etapa) | — |

## Por que pg8000 e SQLAlchemy "puro"

Neste computador, o Controle de Aplicativo do Windows (Smart App Control)
bloqueia DLLs recém-baixadas sem reputação, como as do `psycopg-binary` e
as extensões compiladas do SQLAlchemy. Em vez de desligar essa proteção,
o projeto usa bibliotecas escritas só em Python:

- `pg8000` como driver do PostgreSQL;
- o SQLAlchemy instalado a partir da versão `py3-none-any` (sem extensões
  compiladas). Se o `pip install -r requirements.txt` trouxer a versão
  compilada e ela for bloqueada, reinstale a pura:

  ```powershell
  python -m pip download sqlalchemy==2.1.10 --no-deps --only-binary=:all: --platform any -d wheels
  python -m pip install --force-reinstall --no-deps (Get-ChildItem wheels\sqlalchemy-*.whl)
  ```

O pg8000 executa um comando SQL por vez, por isso a carga divide o script
de estrutura no `;` (`comandos_do_script`).
