from src.db import registry  # noqa: F401  (registra los modelos en Base.metadata)
from src.db.session import Base, engine


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    print('Tablas creadas')


if __name__ == '__main__':
    init_db()
