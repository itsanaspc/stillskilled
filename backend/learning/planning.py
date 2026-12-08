from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from assessments.models import AssessmentVersion
from core.records import Conflict
from practice.models import PracticeLog

from .engine import POLICY, local_day, preferences, recommend
from .models import ActivityTemplate, Event, Item, Plan, Resource

OCCUPIED = (Item.State.PLANNED, Item.State.STARTED, Item.State.COMPLETED)


def lock_account(user):
    get_user_model().objects.select_for_update().only("pk").get(pk=user.pk)


def dates_for(day, weekly=False):
    if not weekly:
        return [day]
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=offset) for offset in range(7)]


def check_day(day, preference, now, *, allow_rest=False):
    today = local_day(preference, now)
    if day < today or day > today + timedelta(days=90):
        raise ValidationError({"date": "Choose today or a date within the next 90 days."})
    if not allow_rest and day.weekday() not in preference.days:
        raise Conflict("This is a rest day in your learning preferences.")


def get_plan(user, day, preference):
    return Plan.objects.get_or_create(
        user=user,
        day=day,
        defaults={
            "timezone": preference.timezone,
            "budget": preference.daily_minutes,
            "max_activities": preference.max_activities,
            "policy": POLICY,
        },
    )[0]


def event(item, action, value=""):
    Event.objects.create(item=item, action=action, value=value)


def availability(items):
    rows = [item.recommendation for item in items]
    assessments = set(
        AssessmentVersion.objects.filter(
            assessment_id__in={row["assessment"] for row in rows if row.get("assessment")},
            status=AssessmentVersion.Status.PUBLISHED,
        ).values_list("assessment_id", flat=True)
    )
    resources = set(
        Resource.objects.filter(
            pk__in={row["resource"] for row in rows if row.get("resource")},
            active=True,
            verification=Resource.Verification.VERIFIED,
        ).values_list("pk", flat=True)
    )
    slugs = {item.pk: item.key.split(":", 1)[1][9:] for item in items if ":activity-" in item.key}
    activities = set(
        ActivityTemplate.objects.filter(
            slug__in=set(slugs.values()),
            active=True,
        ).values_list("slug", flat=True)
    )
    return {
        item.pk
        for item, row in zip(items, rows, strict=True)
        if not item.user_skill.is_archived
        and item.user_skill.skill.is_active
        and item.user_skill.skill.category.is_active
        and ("assessment" not in row or row["assessment"] in assessments)
        and ("resource" not in row or row["resource"] in resources)
        and (item.pk not in slugs or slugs[item.pk] in activities)
    }


def add_item(plan, row, previous=None):
    item = Item.objects.create(
        plan=plan,
        user_skill_id=row["user_skill"],
        key=row["key"],
        minutes=row["minutes"],
        recommendation=row,
        started_at=previous.started_at if previous else None,
        state=previous.state if previous else Item.State.PLANNED,
    )
    event(item, "planned")
    return item


def fit(plan, preference, *, exclude=None):
    rows = list(plan.items.exclude(state=Item.State.CANCELLED).exclude(pk=exclude))
    occupied = [item for item in rows if item.state in OCCUPIED]
    return (
        preference.daily_minutes - sum(item.minutes for item in occupied),
        preference.max_activities - len(occupied),
        {item.key for item in rows},
    )


def week_keys(user, day):
    return set(
        Item.objects.filter(
            plan__user=user, plan__day__in=dates_for(day, True), state__in=OCCUPIED
        ).values_list("key", flat=True)
    )


def cancel(item):
    item.state = Item.State.CANCELLED
    item.save(update_fields=["state", "updated_at"])
    event(item, "cancelled")


@transaction.atomic
def generate(user, day, weekly, regenerate, now=None):
    lock_account(user)
    preference = preferences(user)
    now = now or timezone.now()
    check_day(day, preference, now, allow_rest=weekly)
    if not preference.enabled:
        raise Conflict("Enable personalized planning in your learning preferences.")
    today = local_day(preference, now)
    days = [date for date in dates_for(day, weekly) if today <= date <= today + timedelta(days=90)]
    existing = {
        plan.day: plan
        for plan in Plan.objects.filter(user=user, day__in=days).prefetch_related("items")
    }
    if not regenerate and all(
        date in existing for date in days if date.weekday() in preference.days
    ):
        return [existing[date].pk for date in days if date.weekday() in preference.days]
    candidates = recommend(user, preference, now)
    used = week_keys(user, day)
    if regenerate:
        for plan in existing.values():
            for item in plan.items.all():
                if item.state == Item.State.PLANNED:
                    used.discard(item.key)
    results = []
    for date in days:
        if date.weekday() not in preference.days:
            if regenerate and date in existing:
                for item in existing[date].items.all():
                    if item.state == Item.State.PLANNED:
                        cancel(item)
            continue
        plan = existing.get(date)
        if plan and not regenerate:
            results.append(plan.pk)
            continue
        plan = get_plan(user, date, preference)
        if regenerate:
            rows = list(plan.items.exclude(state=Item.State.CANCELLED))
            planned = {item.key: item for item in rows if item.state == Item.State.PLANNED}
            fixed = [item for item in rows if item.state != Item.State.PLANNED]
            occupied = [item for item in fixed if item.state in OCCUPIED]
            minutes = preference.daily_minutes - sum(item.minutes for item in occupied)
            slots = preference.max_activities - len(occupied)
            keys = {item.key for item in fixed}
        else:
            minutes, slots, keys = fit(plan, preference)
            planned = {}
        if not plan.items.exclude(state__in=(Item.State.PLANNED, Item.State.CANCELLED)).exists():
            plan.budget, plan.max_activities, plan.timezone = (
                preference.daily_minutes,
                preference.max_activities,
                preference.timezone,
            )
            plan.save(update_fields=["budget", "max_activities", "timezone", "updated_at"])
        for row in candidates:
            if slots <= 0:
                break
            if row["key"] in used | keys or row["minutes"] > minutes:
                continue
            prior = planned.pop(row["key"], None)
            if prior and prior.recommendation != row:
                cancel(prior)
                prior = None
            if prior is None:
                add_item(plan, row)
            used.add(row["key"])
            minutes -= row["minutes"]
            slots -= 1
        for old in planned.values():
            cancel(old)
        results.append(plan.pk)
    return results


@transaction.atomic
def update_item(user, item_id, action, data, now=None):
    lock_account(user)
    item = get_object_or_404(
        Item.objects.select_related("plan", "user_skill__skill__category"),
        pk=item_id,
        plan__user=user,
    )
    preference = preferences(user)
    now = now or timezone.now()
    if action == "feedback":
        last = item.events.filter(action="feedback").order_by("-pk").first()
        if (
            not last
            or last.value != data["value"]
            or (preference.feedback_reset_at and last.created_at <= preference.feedback_reset_at)
        ):
            event(item, action, data["value"])
        return item
    terminal = {
        "start": Item.State.STARTED,
        "complete": Item.State.COMPLETED,
        "skip": Item.State.SKIPPED,
        "reschedule": Item.State.RESCHEDULED,
        "replace": Item.State.CANCELLED,
    }
    if item.state == terminal[action]:
        return item.successor if action in ("reschedule", "replace") and item.successor_id else item
    if item.state not in (Item.State.PLANNED, Item.State.STARTED):
        raise Conflict("This activity is already closed.")
    if action in ("start", "reschedule") and not availability([item]):
        raise Conflict("This activity is unavailable. Replace or skip it.")
    if action == "start":
        item.started_at = now
    if action == "complete":
        log_id = data.get("practice_log")
        if log_id:
            log = get_object_or_404(
                PracticeLog, pk=log_id, user_skill=item.user_skill, user_skill__user=user
            )
            if Item.objects.filter(practice_log=log).exclude(pk=item.pk).exists():
                raise Conflict("This practice record already belongs to another activity.")
            item.practice_log = log
        item.completed_at, item.actual_minutes = now, data.get("actual_minutes")
    if action in ("reschedule", "replace"):
        if not preference.enabled:
            raise Conflict("Enable personalized planning to change upcoming activities.")
        destination = data["date"] if action == "reschedule" else item.plan.day
        if destination == item.plan.day and action == "reschedule":
            raise ValidationError({"date": "Choose a different date."})
        check_day(destination, preference, now)
        target = get_plan(user, destination, preference)
        minutes, slots, keys = fit(target, preference, exclude=item.pk)
        candidates = (
            [item.recommendation] if action == "reschedule" else recommend(user, preference, now)
        )
        used = week_keys(user, destination)
        if action == "reschedule":
            used.discard(item.key)
        row = next(
            (
                row
                for row in candidates
                if slots > 0
                and row["minutes"] <= minutes
                and row["key"] not in keys | used
                and (action == "reschedule" or row["key"] != item.key)
            ),
            None,
        )
        if row is None:
            raise Conflict(
                "No matching activity fits the remaining time. Choose another day or adjust your budget."
            )
        item.successor = add_item(target, row, item if action == "reschedule" else None)
    item.state = terminal[action]
    item.save()
    event(item, action)
    return item.successor if item.successor_id else item


def progress(user, start, end, today):
    rows = (
        Item.objects.filter(plan__user=user, plan__day__range=(start, end))
        .exclude(
            state__in=(Item.State.CANCELLED, Item.State.RESCHEDULED),
        )
        .select_related("plan", "practice_log", "user_skill__skill")
    )
    days = {
        start + timedelta(days=offset): {"planned": 0, "completed": 0, "reported_minutes": 0}
        for offset in range((end - start).days + 1)
    }
    goals = {}
    history = []
    for item in rows.order_by("-completed_at", "-pk"):
        skill = goals.setdefault(
            item.user_skill_id,
            {
                "user_skill": item.user_skill_id,
                "skill": item.user_skill.skill.name,
                "planned": 0,
                "completed": 0,
            },
        )
        day = days[item.plan.day]
        day["planned"] += 1
        skill["planned"] += 1
        if item.state == Item.State.COMPLETED:
            day["completed"] += 1
            skill["completed"] += 1
            day["reported_minutes"] += (
                item.practice_log.duration_minutes
                if item.practice_log_id
                else item.actual_minutes or 0
            )
            history.append(
                {
                    "id": item.pk,
                    "title": item.recommendation["title"],
                    "completed_at": item.completed_at,
                }
            )
    return {
        "days": [{"date": day.isoformat(), **value} for day, value in days.items()],
        "today": days.get(today),
        "planned": sum(day["planned"] for day in days.values()),
        "completed": sum(day["completed"] for day in days.values()),
        "reported_minutes": sum(day["reported_minutes"] for day in days.values()),
        "skills": list(goals.values()),
        "history": history[:20],
    }
