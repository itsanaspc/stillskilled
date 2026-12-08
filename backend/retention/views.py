from collections import Counter
from datetime import datetime

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.records import WorkspacePagination
from skills.selectors import owned_skills

from .calculation import RISKS, forecast
from .engine import evaluate, evaluated_batches
from .models import RetentionConfiguration, SkillRetentionSnapshot
from .selectors import tracks_with_availability


class PortfolioFilter(serializers.Serializer):
    ids = serializers.RegexField(r"\A[0-9]{1,18}(,[0-9]{1,18}){0,99}\Z", required=False)

    def validate_ids(self, value):
        return {int(item) for item in value.split(",")}


class RetentionView(PrivateResponseView):
    def current(self):
        return RetentionConfiguration.objects.first(), timezone.now()

    def track(self, pk):
        return get_object_or_404(tracks_with_availability(owned_skills(self.request.user)), pk=pk)

    def active(self):
        return owned_skills(self.request.user).filter(is_archived=False)

    def paginate(self, items):
        self.pager = WorkspacePagination()
        return self.pager.paginate_queryset(items, self.request, view=self)


class Portfolio(RetentionView):
    def get(self, request):
        form = PortfolioFilter(data=request.query_params)
        form.is_valid(raise_exception=True)
        track_ids = form.validated_data.get("ids")
        tracks = owned_skills(request.user).filter(pk__in=track_ids) if track_ids else self.active()
        page = self.paginate(
            tracks_with_availability(tracks).order_by("skill__normalized_name", "pk")
        )
        config, now = self.current()
        return self.pager.get_paginated_response(list(evaluate(page, config, now)))


def priority_rows(rows):
    return sorted(
        rows,
        key=lambda row: (
            row["recommendation"]["priority"],
            row["skill_name"].casefold(),
            row["user_skill"],
        ),
    )


def recommendation_data(row):
    return {
        key: row[key]
        for key in ("user_skill", "catalogue_skill", "skill_name", "risk", "recommendation")
    }


class Summary(RetentionView):
    def get(self, request):
        configuration, now = self.current()
        rows = list(evaluated_batches(self.active(), configuration, now))
        counts = Counter(row["risk"] for row in rows)
        candidates = priority_rows(row for row in rows if row["recommendation"])
        return Response(
            {
                "calculated_at": now,
                "algorithm": configuration.algorithm,
                "configuration": configuration.version,
                "active_count": len(rows),
                "risk_counts": {risk: counts[risk] for risk in RISKS},
                "recommendations": [recommendation_data(row) for row in candidates[:5]],
            }
        )


class Recommendations(RetentionView):
    def get(self, request):
        configuration, now = self.current()
        candidates = priority_rows(
            row
            for row in evaluated_batches(self.active(), configuration, now)
            if row["recommendation"]
        )
        page = self.paginate(candidates)
        return self.pager.get_paginated_response([recommendation_data(row) for row in page])


class Detail(RetentionView):
    def get(self, request, track_id):
        tracked = self.track(track_id)
        config, now = self.current()
        return Response(next(evaluate([tracked], config, now)))


class History(RetentionView):
    def get(self, request, track_id):
        tracked = self.track(track_id)
        page = self.paginate(
            SkillRetentionSnapshot.objects.filter(user_skill=tracked).select_related(
                "configuration"
            )
        )
        return self.pager.get_paginated_response(
            [
                {
                    "calculation_day": row.calculation_day,
                    "calculated_at": row.calculated_at,
                    "configuration": row.configuration_id,
                    "algorithm": row.configuration.algorithm,
                    "index": float(row.index) if row.index is not None else None,
                    "risk": row.risk,
                    "quality": row.quality,
                    "parameters": row.parameters,
                    "inputs": row.inputs,
                    "evidence_available": row.baseline_evidence_id is not None,
                }
                for row in page
            ]
        )


class Forecast(RetentionView):
    def get(self, request, track_id):
        tracked = self.track(track_id)
        config, now = self.current()
        row = next(evaluate([tracked], config, now))
        projection = (
            forecast(
                datetime.fromisoformat(row["baseline"]["measured_at"]),
                now,
                row["parameters"],
            )
            if row["baseline"]
            else {"points": [], "crossings": []}
        )
        return Response(
            {
                "calculated_at": now,
                "algorithm": config.algorithm,
                "configuration": config.version,
                "current_index": row["index"],
                "risk": row["risk"],
                "assumption": "Experimental projection assuming no new qualifying assessment and unchanged model parameters.",
                **projection,
            }
        )
