
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import func, text
from typing import Any, Optional

from app.core.database import get_db

from app.models import (
    Quote,
    RuleSetVersion,
    PromotionRule,
    QuoteLine,
    PromotionTrace,
    Product
)

from app.services.quote_service import create_quote, replay_quote
from app.services.refund_service import calculate_partial_refund


app = FastAPI(
    title="SmartPromo",
    description="Intelligent Promotion and Pricing Engine",
    version="1.0.0"
)


# REQUEST MODELS

class CartItem(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_price_minor: Optional[int] = Field(default=None, ge=0)


class QuoteRequest(BaseModel):
    customer_id: str
    cart: list[CartItem]


class PromotionRuleInput(BaseModel):
    name: str
    promotion_type: str
    rule_config: dict[str, Any]
    priority: int = 0
    exclusivity_group: Optional[str] = None
    is_active: bool = True


class PublishRulesRequest(BaseModel):
    rules: list[PromotionRuleInput]


class RefundRequest(BaseModel):
    return_quantity: int = Field(gt=0)


# HOME API

@app.get("/")
def home():
    return {
        "project": "SmartPromo",
        "message": "Promotion and Pricing Engine is running",
        "status": "success"
    }


# HEALTH API

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "SmartPromo Backend"
    }


# CREATE QUOTE API

@app.post("/quotes")
def create_new_quote(
    request: QuoteRequest,
    db: Session = Depends(get_db)
):
    try:
        if not request.cart:
            raise HTTPException(
                status_code=400,
                detail="Cart cannot be empty"
            )

        # Fetch active rule-set version
        active_version = (
            db.query(RuleSetVersion)
            .filter(RuleSetVersion.is_active.is_(True))
            .one_or_none()
        )

        if active_version is None:
            raise HTTPException(
                status_code=400,
                detail="No active promotion rule version found"
            )

        # Fetch all active promotion rules for this version
        rules = (
            db.query(PromotionRule)
            .filter(
                PromotionRule.rule_set_version_id == active_version.id,
                PromotionRule.is_active.is_(True)
            )
            .all()
        )

        # Fetch all unique products in ONE database query
        product_ids = {
            item.product_id for item in request.cart
        }

        products = (
            db.query(Product)
            .filter(Product.id.in_(product_ids))
            .all()
        )

        product_map = {
            product.id: product
            for product in products
        }

        # Build cart using trusted database prices
        cart = []

        for item in request.cart:
            product = product_map.get(item.product_id)

            if product is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {item.product_id} not found"
                )

            cart.append({
                "product_id": product.id,
                "quantity": item.quantity,
                "unit_price_minor": product.price_minor,
                "category": product.category
            })

        # Calculate subtotal
        subtotal = sum(
            item["unit_price_minor"] * item["quantity"]
            for item in cart
        )

        # Calculate and save quote
        quote = create_quote(
            db=db,
            customer_id=request.customer_id,
            subtotal_minor=subtotal,
            discount_minor=0,
            promotion_rules=rules,
            cart_snapshot=cart
        )

        return {
            "message": "Quote created successfully",
            "quote_id": quote.id,
            "rule_set_version_id": quote.rule_set_version_id,
            "subtotal_minor": quote.subtotal_minor,
            "discount_minor": quote.discount_minor,
            "total_minor": quote.total_minor
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create quote"
        )


# GET QUOTE API

@app.get("/quotes/{quote_id}")
def get_quote(
    quote_id: int,
    db: Session = Depends(get_db)
):
    quote = (
        db.query(Quote)
        .options(
            selectinload(Quote.lines),
            selectinload(Quote.traces)
        )
        .filter(Quote.id == quote_id)
        .one_or_none()
    )

    if quote is None:
        raise HTTPException(
            status_code=404,
            detail="Quote not found"
        )

    return {
        "quote_id": quote.id,
        "customer_id": quote.customer_id,
        "rule_set_version_id": quote.rule_set_version_id,
        "subtotal_minor": quote.subtotal_minor,
        "discount_minor": quote.discount_minor,
        "total_minor": quote.total_minor,

        "lines": [
            {
                "line_id": line.id,
                "product_id": line.product_id,
                "quantity": line.quantity,
                "unit_price_minor": line.unit_price_minor,
                "discount_minor": line.discount_minor,
                "final_total_minor": line.final_total_minor
            }
            for line in quote.lines
        ],

        "traces": [
            {
                "promotion_rule_id": trace.promotion_rule_id,
                "status": trace.status,
                "reason": trace.reason,
                "savings_minor": trace.savings_minor
            }
            for trace in quote.traces
        ]
    }


# REPLAY QUOTE API

@app.get("/quotes/{quote_id}/replay")
def replay_existing_quote(
    quote_id: int,
    db: Session = Depends(get_db)
):
    try:
        return replay_quote(db, quote_id)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# PARTIAL REFUND PREVIEW API

@app.post("/quotes/{quote_id}/refund/{line_id}")
def preview_partial_refund(
    quote_id: int,
    line_id: int,
    request: RefundRequest,
    db: Session = Depends(get_db)
):
    try:
        line = (
            db.query(QuoteLine)
            .filter(
                QuoteLine.id == line_id,
                QuoteLine.quote_id == quote_id
            )
            .one_or_none()
        )

        if line is None:
            raise HTTPException(
                status_code=404,
                detail="Quote line not found"
            )

        refund_minor = calculate_partial_refund(
            quantity=line.quantity,
            unit_price_minor=line.unit_price_minor,
            total_discount_minor=line.discount_minor,
            return_quantity=request.return_quantity
        )

        return {
            "message": "Refund calculated successfully",
            "quote_id": quote_id,
            "line_id": line_id,
            "original_quantity": line.quantity,
            "return_quantity": request.return_quantity,
            "refund_minor": refund_minor,
            "currency_unit": "minor_units",
            "note": (
                "This is a refund preview. "
                "No payment or refund transaction has been processed."
            )
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to calculate refund"
        )


# PUBLISH PROMOTION RULES API

@app.post("/rules/publish")
def publish_rules(
    request: PublishRulesRequest,
    db: Session = Depends(get_db)
):
    try:
        # Serialize concurrent rule publications
        db.execute(
            text("SELECT pg_advisory_xact_lock(731942)")
        )

        current_version = (
            db.query(func.max(RuleSetVersion.version))
            .scalar()
        )

        next_version = (current_version or 0) + 1

        # Deactivate the previous active version
        db.query(RuleSetVersion).filter(
            RuleSetVersion.is_active.is_(True)
        ).update(
            {"is_active": False},
            synchronize_session=False
        )

        # Create the new version
        new_version = RuleSetVersion(
            version=next_version,
            is_active=True
        )

        db.add(new_version)
        db.flush()

        # Add promotion rules to the new version
        for rule in request.rules:
            db.add(
                PromotionRule(
                    rule_set_version_id=new_version.id,
                    name=rule.name,
                    promotion_type=rule.promotion_type,
                    rule_config=rule.rule_config,
                    priority=rule.priority,
                    exclusivity_group=rule.exclusivity_group,
                    is_active=rule.is_active
                )
            )

        # Publish everything atomically
        db.commit()
        db.refresh(new_version)

        return {
            "message": "Promotion rules published successfully",
            "version": new_version.version,
            "version_id": new_version.id,
            "rules_count": len(request.rules)
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to publish promotion rules"
        )
