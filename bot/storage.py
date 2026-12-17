from sqlalchemy import Boolean, Column, Date, Integer, String, create_engine, select
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = ({"sqlite_autoincrement": True},)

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
        with self.session() as db:
            sub = Subscription(owner=owner, **values)
            db.add(sub)
            db.commit()
        return sub

    def subscriptions(self, owner=None):
        query = select(Subscription).order_by(Subscription.id)
        if owner is not None:
            query = query.where(Subscription.owner == owner)
        with self.session() as db:
            return db.scalars(query).all()

    def change(self, owner, ident, action):
        with self.session() as db:
            sub = db.get(Subscription, ident)
            if sub is None or sub.owner != owner:
                return None
            if action == "ask":
                return sub
            if action == "delete":
                db.delete(sub)
            elif action == "unused":
                sub.unused = True
            elif action == "used":
                sub.unused = False
            db.commit()
            return sub

    def mark_sent(self, ident, day, payment, trial):
        with self.session() as db:
            sub = db.get(Subscription, ident)
            if sub is None:
                return
            if payment:
                sub.notified_payment = day
            if trial:
                sub.notified_trial = day
            db.commit()
