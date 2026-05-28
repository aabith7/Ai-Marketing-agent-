from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    ForeignKey,
    DateTime,
    Text
)

from sqlalchemy.orm import relationship
from datetime import datetime

from database import Base


# =========================
# PRODUCTS TABLE
# =========================

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String, nullable=False)

    category = Column(String)
    sub_category = Column(String)

    color = Column(String)
    size = Column(String)

    style = Column(String)
    fit = Column(String)

    fabric = Column(String)

    gender = Column(String)
    season = Column(String)

    price = Column(Float)
    cost_price = Column(Float)

    stock_quantity = Column(Integer)

    is_new_product = Column(Boolean, default=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    sales = relationship("Sale", back_populates="product")
    views = relationship("ProductView", back_populates="product")
    reports = relationship("MarketingReport", back_populates="product")


# =========================
# SALES TABLE
# =========================

class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, ForeignKey("products.id"))

    sale_date = Column(DateTime, default=datetime.utcnow)

    quantity_sold = Column(Integer)

    selling_price = Column(Float)

    revenue = Column(Float)

    # Relationship
    product = relationship("Product", back_populates="sales")


# =========================
# PRODUCT VIEWS TABLE
# =========================

class ProductView(Base):
    __tablename__ = "product_views"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, ForeignKey("products.id"))

    view_date = Column(DateTime, default=datetime.utcnow)

    view_count = Column(Integer)

    # Relationship
    product = relationship("Product", back_populates="views")


# =========================
# MARKETING REPORTS TABLE
# =========================

class MarketingReport(Base):
    __tablename__ = "marketing_reports"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, ForeignKey("products.id"))

    similar_products = Column(Text)

    sales_summary = Column(Text)

    trend_summary = Column(Text)

    recommendation = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    product = relationship("Product", back_populates="reports")