import os
from celery import Celery
from . import booking

celery = Celery("seatrush", broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"))
celery.conf.beat_schedule = {name: {"task": name, "schedule": 10.0} for name in ("expire", "reconcile")}

@celery.task(name="expire")
def expire():
    booking.expire()

@celery.task(name="reconcile")
def reconcile():
    booking.reconcile()
