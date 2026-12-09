
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Text,
    Index
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


# 1. Product details
class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    category = Column(String(100), nullable=False)
    price_minor = Column(Integer, nullable=False)


# 2. Rule set versions
class RuleSetVersion(Base):
    __tablename__ = "rule_set_versions"

    id = Column(Integer, primary_key=True, index=True)
    version = Column(Integer, unique=True, nullable=False)
    is_active = Column(Boolean, default=False, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    promotion_rules = relationship(
        "PromotionRule",
        back_populates="rule_set",
        cascade="all, delete-orphan"
    )


# 3. Promotion rules
class PromotionRule(Base):
    __tablename__ = "promotion_rules"

    id = Column(Integer, primary_key=True, index=True)

    rule_set_version_id = Column(
        Integer,
        ForeignKey("rule_set_versions.id"),
        nullable=False
    )

    name = Column(String(150), nullable=False)
    promotion_type = Column(String(50), nullable=False)
    rule_config = Column(JSON, nullable=False)
    priority = Column(Integer, default=0, nullable=False)
    exclusivity_group = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    rule_set = relationship(
        "RuleSetVersion",
        back_populates="promotion_rules"
    )


# 4. Customer quotes
class Quote(Base):
    __tablename__ = "quotes"

    id = Column(Integer, primary_key=True, index=True)

    customer_id = Column(String(100), nullable=False)

    rule_set_version_id = Column(
        Integer,
        ForeignKey("rule_set_versions.id"),
        nullable=False
    )

    rule_snapshot = Column(
        JSON,
        nullable=False,
        default=list
    )

    cart_snapshot = Column(
        JSON,
        nullable=False,
        default=list
    )

    subtotal_minor = Column(Integer, nullable=False)
    discount_minor = Column(Integer, nullable=False)
    total_minor = Column(Integer, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    lines = relationship(
        "QuoteLine",
        back_populates="quote",
        cascade="all, delete-orphan"
    )

    traces = relationship(
        "PromotionTrace",
        back_populates="quote",
        cascade="all, delete-orphan"
    )


# 5. Quote line items and discount allocations
class QuoteLine(Base):
    __tablename__ = "quote_lines"

    id = Column(Integer, primary_key=True, index=True)

    quote_id = Column(
        Integer,
        ForeignKey("quotes.id"),
        nullable=False
    )

    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        nullable=False
    )

    quantity = Column(Integer, nullable=False)
    unit_price_minor = Column(Integer, nullable=False)
    discount_minor = Column(Integer, default=0, nullable=False)
    final_total_minor = Column(Integer, nullable=False)

    quote = relationship(
        "Quote",
        back_populates="lines"
    )

    product = relationship("Product")


# 6. Applied and rejected promotion trace
class PromotionTrace(Base):
    __tablename__ = "promotion_traces"

    id = Column(Integer, primary_key=True, index=True)

    quote_id = Column(
        Integer,
        ForeignKey("quotes.id"),
        nullable=False
    )

    promotion_rule_id = Column(Integer, nullable=True)
    status = Column(String(20), nullable=False)
    reason = Column(Text, nullable=True)
    savings_minor = Column(Integer, default=0, nullable=False)
    details = Column(JSON, nullable=True)

    quote = relationship(
        "Quote",
        back_populates="traces"
    )


# 7. Customer promotion redemption records
class Redemption(Base):
    __tablename__ = "redemptions"

    id = Column(Integer, primary_key=True, index=True)

    customer_id = Column(String(100), nullable=False)

    promotion_rule_id = Column(
        Integer,
        ForeignKey("promotion_rules.id"),
        nullable=False
    )

    quote_id = Column(
        Integer,
        ForeignKey("quotes.id"),
        nullable=True
    )

    redeemed_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        Index(
            "idx_customer_rule_redeemed",
            "customer_id",
            "promotion_rule_id",
            "redeemed_at"
        ),
    )


# 8. Customer visit history for Nth-visit promotions
class CustomerVisit(Base):
    __tablename__ = "customer_visits"

    id = Column(Integer, primary_key=True, index=True)

    customer_id = Column(String(100), nullable=False)

    visited_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        Index(
            "idx_customer_visit_date",
            "customer_id",
            "visited_at"
        ),
    )
