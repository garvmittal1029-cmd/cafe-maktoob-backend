from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ContactMessage,
    GalleryImage,
    MenuItem,
    NewsletterSubscriber,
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

