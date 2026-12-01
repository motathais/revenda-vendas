from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker


def criar_engine(url_banco: str) -> Engine:
    opcoes: dict[str, object] = {"pool_pre_ping": True}
    if url_banco.startswith("sqlite"):
        opcoes["connect_args"] = {"check_same_thread": False}
    return create_engine(url_banco, **opcoes)


def criar_fabrica_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def banco_disponivel(fabrica_sessoes: sessionmaker[Session]) -> bool:
    try:
        with fabrica_sessoes() as sessao:
            sessao.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
