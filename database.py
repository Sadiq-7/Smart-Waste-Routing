from __future__ import annotations

import os
os.environ.setdefault("SQLALCHEMY_SKIP_CEXT", "1")
from datetime import datetime
from typing import Iterator

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker


DATABASE_PATH = os.getenv("SMART_WASTE_DB", os.path.join(os.path.dirname(__file__), "smart_waste.db"))
engine = create_engine(f"sqlite:///{DATABASE_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class WasteBin(Base):
    __tablename__ = "waste_bins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bin_code: Mapped[str] = mapped_column(String(30), unique=True)
    location: Mapped[str] = mapped_column(String(150))
    zone: Mapped[str] = mapped_column(String(30), default="Domestic")
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    capacity_liters: Mapped[int] = mapped_column(Integer, default=240)
    fill_percentage: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(30), default="Active")
    collection_history: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    registration_number: Mapped[str] = mapped_column(String(30), unique=True)
    vehicle_type: Mapped[str] = mapped_column(String(50), default="Collection Truck")
    capacity_kg: Mapped[float] = mapped_column(Float, default=5000)
    availability: Mapped[str] = mapped_column(String(30), default="Available")
    assigned_route: Mapped[str | None] = mapped_column(String(100), nullable=True)
    distance_travelled_km: Mapped[float] = mapped_column(Float, default=0)
    fuel_consumed_liters: Mapped[float] = mapped_column(Float, default=0)
    collection_status: Mapped[str] = mapped_column(String(30), default="Idle")
    latitude: Mapped[float] = mapped_column(Float, default=12.9296)
    longitude: Mapped[float] = mapped_column(Float, default=77.6225)


class CollectionRecord(Base):
    __tablename__ = "collection_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bin_id: Mapped[int] = mapped_column(ForeignKey("waste_bins.id"))
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    waste_kg: Mapped[float] = mapped_column(Float, default=0)
    route_name: Mapped[str | None] = mapped_column(String(100), nullable=True)


class RouteRecord(Base):
    __tablename__ = "route_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100))
    route_type: Mapped[str] = mapped_column(String(30))
    distance_km: Mapped[float] = mapped_column(Float)
    estimated_time_minutes: Mapped[float] = mapped_column(Float)
    fuel_liters: Mapped[float] = mapped_column(Float)
    cost: Mapped[float] = mapped_column(Float)
    co2_kg: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_type: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(20))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    related_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    description: Mapped[str] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)


class HistoricalMetric(Base):
    __tablename__ = "historical_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[datetime] = mapped_column(DateTime)
    waste_collected_kg: Mapped[float] = mapped_column(Float)
    distance_km: Mapped[float] = mapped_column(Float)
    fuel_liters: Mapped[float] = mapped_column(Float)
    co2_saved_kg: Mapped[float] = mapped_column(Float)


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(80), unique=True)
    value: Mapped[str] = mapped_column(String(255))


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
