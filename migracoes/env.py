"""Configuração do Alembic. A URL do banco vem da mesma configuração usada pela aplicação."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool, text

from vendas.adaptadores.persistencia.modelos import Base
from vendas.infraestrutura.configuracao import obter_configuracao

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", obter_configuracao().url_banco)
target_metadata = Base.metadata
CHAVE_TRAVA_MIGRACAO = 7_412_002


def migrar_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def migrar_online() -> None:
    conexao_banco = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with conexao_banco.connect() as conexao:
        # Com várias réplicas subindo juntas, cada uma roda as migrações no seu
        # initContainer. A trava (advisory lock) do PostgreSQL faz com que apenas
        # uma execute por vez; as demais esperam e encontram o banco já atualizado.
        if conexao.dialect.name == "postgresql":
            conexao.execute(
                text("SELECT pg_advisory_lock(:chave)"), {"chave": CHAVE_TRAVA_MIGRACAO}
            )
            conexao.commit()
        context.configure(connection=conexao, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    migrar_offline()
else:
    migrar_online()
