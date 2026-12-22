"""S37-03: media jobs go to the media queue under their own task name."""

import uuid

from app.core import jobs
from app.core.jobs import EXECUTE_MEDIA, EXECUTE_TASK


class FakeCelery:
    def __init__(self):
        self.sent = []

    def send_task(self, name, **options):
        self.sent.append((name, options["queue"], options["args"]))


def test_a_media_job_goes_to_the_media_queue_and_the_rest_does_not(
    app, ctx, real_send, monkeypatch
):
    fake = FakeCelery()
    monkeypatch.setitem(app.extensions, "celery", fake)
    media, other = uuid.uuid4(), uuid.uuid4()

    real_send(media, "media")
    real_send(other, "background")

    assert fake.sent == [
        (EXECUTE_MEDIA, "media", [str(media)]),
        (EXECUTE_TASK, "background", [str(other)]),
    ]


def test_the_celery_app_knows_the_media_task_and_the_queue_is_declared(app):
    celery = app.extensions["celery"]
    celery.loader.import_default_modules()
    assert EXECUTE_MEDIA in celery.tasks
    assert "media" in {queue.name for queue in celery.conf.task_queues}
    assert jobs.MEDIA == "media"


def test_the_media_queue_is_one_a_job_may_name():
    from app.engine.tools import jobs as registry

    assert "media" in registry.known_queues()
