from sqlalchemy.orm import Session
from app.models import Notification


def create_notification(
    db: Session,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    complaint_id: int | None = None,
    channel: str = "IN_APP",
) -> Notification:
    notif = Notification(
        user_id=user_id,
        complaint_id=complaint_id,
        event_type=event_type,
        title=title,
        message=message,
        channel=channel,
        is_read=False,
    )
    db.add(notif)
    return notif
