from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ContactMessage,
    GalleryImage,
    MenuItem,
    NewsletterSubscriber,
    Order,
    OrderItem,
    Special,
)
from app.schemas import (
    ActionResponse,
    ContactCreate,
    GalleryImageOut,
    HealthResponse,
    MenuCategory,
    MenuItemOut,
    NewsletterCreate,
    OrderCreate,
    OrderItemOut,
    OrderResponse,
    SpecialOut,
)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Health check endpoint for Render and uptime monitors."""
    return HealthResponse(status="ok")


@router.get("/menu", response_model=list[MenuItemOut], tags=["menu"])
def get_menu(
    category: MenuCategory | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[MenuItem]:
    """Return available menu items ordered for display."""
    query = db.query(MenuItem).filter(MenuItem.is_available.is_(True))
    if category is not None:
        query = query.filter(MenuItem.category == category)
    return query.order_by(MenuItem.sort_order.asc(), MenuItem.id.asc()).all()


@router.get("/todays-special", response_model=list[SpecialOut], tags=["specials"])
def get_todays_special(db: Session = Depends(get_db)) -> list[Special]:
    """Return active specials with the featured item first."""
    return (
        db.query(Special)
        .filter(Special.is_active.is_(True))
        .order_by(Special.is_featured.desc(), Special.id.asc())
        .all()
    )


@router.get("/gallery", response_model=list[GalleryImageOut], tags=["gallery"])
def get_gallery(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[GalleryImage]:
    """Return gallery images ordered for masonry display."""
    query = db.query(GalleryImage)
    if category is not None and category != "all":
        query = query.filter(GalleryImage.category == category)
    return query.order_by(GalleryImage.sort_order.asc(), GalleryImage.id.asc()).all()


@router.post(
    "/contact",
    response_model=ActionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["contact"],
)
def submit_contact(
    payload: ContactCreate,
    db: Session = Depends(get_db),
) -> ActionResponse:
    """Persist a contact inquiry from the website form."""
    entry = ContactMessage(
        name=payload.name,
        email=payload.email,
        message=payload.message,
    )
    db.add(entry)
    db.commit()
    return ActionResponse(
        success=True,
        message="Thank you for reaching out! We'll get back to you soon.",
    )


@router.post(
    "/newsletter",
    response_model=ActionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["newsletter"],
)
def subscribe_newsletter(
    payload: NewsletterCreate,
    db: Session = Depends(get_db),
) -> ActionResponse:
    """Subscribe an email address to the Coffee Club newsletter."""
    existing = (
        db.query(NewsletterSubscriber)
        .filter(NewsletterSubscriber.email == payload.email)
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already subscribed.",
        )

    subscriber = NewsletterSubscriber(email=payload.email)
    db.add(subscriber)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already subscribed.",
        ) from exc

    return ActionResponse(
        success=True,
        message="Welcome to the Coffee Club!",
    )


def _build_catalog_lookup(db: Session) -> dict[str, tuple[str, float]]:
    """Build case-insensitive name -> (canonical_name, price) catalog from menu and specials."""
    catalog: dict[str, tuple[str, float]] = {}
    for menu_item in db.query(MenuItem).filter(MenuItem.is_available.is_(True)).all():
        catalog[menu_item.name.strip().lower()] = (menu_item.name, float(menu_item.price))
    for special in db.query(Special).filter(Special.is_active.is_(True)).all():
        catalog[special.name.strip().lower()] = (special.name, float(special.price))
    return catalog


@router.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["orders"],
)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
) -> OrderResponse:
    """Create a pickup or delivery order with server-verified catalog pricing."""
    catalog = _build_catalog_lookup(db)
    aggregated: dict[str, tuple[str, float, int]] = {}

    for requested in payload.items:
        key = requested.name.lower()
        if key not in catalog:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown or unavailable menu item: {requested.name}",
            )
        canonical_name, unit_price = catalog[key]
        if key in aggregated:
            _, _, prev_qty = aggregated[key]
            aggregated[key] = (canonical_name, unit_price, prev_qty + requested.quantity)
        else:
            aggregated[key] = (canonical_name, unit_price, requested.quantity)

    order_items: list[OrderItem] = []
    total_amount = 0.0
    for canonical_name, unit_price, quantity in aggregated.values():
        line_total = round(unit_price * quantity, 2)
        total_amount = round(total_amount + line_total, 2)
        order_items.append(
            OrderItem(
                item_name=canonical_name,
                unit_price=unit_price,
                quantity=quantity,
                line_total=line_total,
            )
        )

    order = Order(
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        customer_phone=payload.customer_phone,
        fulfillment_type=payload.fulfillment_type,
        notes=payload.notes,
        total_amount=total_amount,
        status="confirmed",
        items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    return OrderResponse(
        success=True,
        order_id=order.id,
        status=order.status,
        fulfillment_type=order.fulfillment_type,
        total_amount=order.total_amount,
        message=f"Thank you, {order.customer_name}! Your {order.fulfillment_type} order #{order.id} is confirmed.",
        items=[OrderItemOut.model_validate(item) for item in order.items],
    )


@router.get("/orders/{order_id}", response_model=OrderResponse, tags=["orders"])
def get_order(order_id: int, db: Session = Depends(get_db)) -> OrderResponse:
    """Retrieve a previously placed order by ID."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return OrderResponse(
        success=True,
        order_id=order.id,
        status=order.status,
        fulfillment_type=order.fulfillment_type,
        total_amount=order.total_amount,
        message=f"Order #{order.id} ({order.status})",
        items=[OrderItemOut.model_validate(item) for item in order.items],
    )

