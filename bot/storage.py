from typing import ClassVar

from sqlalchemy import Boolean, Column, Date, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__: ClassVar = {"sqlite_autoincrement": True}

    id = Column(Integer, primary_key=True)
    owner = Column(Integer, nullable=False, index=True)
    name = Column(String, nullable=False)
    cents = Column(Integer, nullable=False)
    currency = Column(String, nullable=False)
    period = Column(String, nullable=False)
    first = Column(Date, nullable=False)
    category = Column(String, nullable=False)
    trial = Column(Date)
    lead = Column(Integer, nullable=False)
    unused = Column(Boolean, nullable=False, default=False)
    notified_payment = Column(Date)
    notified_trial = Column(Date)


class Store:
    def __init__(self, path):
        self.engine = create_engine(f"sqlite:///{path}")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine, expire_on_commit=False)

    def add(self, owner, **values):
        with self.session.begin() as db:
            sub = Subscription(owner=owner, **values)
            db.add(sub)
        return sub

    def subscriptions(self, owner=None):
        with self.session() as db:
            query = db.query(Subscription)
            if owner is not None:
                query = query.filter_by(owner=owner)
            return query.order_by(Subscription.id).all()

    def change(self, owner, ident, action):
        with self.session.begin() as db:
            sub = db.query(Subscription).filter_by(id=ident, owner=owner).first()
            if sub is None:
                return None
            if action == "delete":
                db.delete(sub)
            elif action == "unused":
                sub.unused = True
            elif action == "used":
                sub.unused = False
            return sub

    def mark_sent(self, ident, day, payment, trial):
        with self.session.begin() as db:
            sub = db.get(Subscription, ident)
            if sub is None:
                return
            if payment:
                sub.notified_payment = day
            if trial:
                sub.notified_trial = day
