from django.urls import path

from . import views


def endpoint(route, view, *methods, **kwargs):
    return path(route, view.as_view(http_method_names=[*methods, "options"], **kwargs))


root = "organisations/"
scoped = root + "<uuid:org_id>/"
urlpatterns = [
    endpoint(root, views.DirectoryView, "get", "post"),
    endpoint("me/organisations/", views.DirectoryView, "get"),
    endpoint(root + "accept/", views.ClaimView, "post"),
    endpoint(scoped, views.WorkspaceView, "get", "patch"),
    endpoint(scoped + "ownership/<str:action>/", views.OwnershipView, "post"),
    endpoint(scoped + "members/", views.MemberView, "get"),
    endpoint(scoped + "members/<int:member_id>/", views.MemberView, "get", "patch", "delete"),
    endpoint(scoped + "members/<int:member_id>/activate/", views.ActivateView, "post"),
    endpoint(scoped + "invitations/", views.InvitationView, "get", "post"),
    endpoint(scoped + "invitations/<int:object_id>/", views.InvitationView, "delete"),
    endpoint(scoped + "requirements/", views.RequirementView, "get", "post"),
    endpoint(
        scoped + "requirements/<int:object_id>/", views.RequirementView, "get", "patch", "delete"
    ),
    endpoint(
        scoped + "requirements/<int:object_id>/versions/", views.RequirementHistoryView, "get"
    ),
    endpoint(scoped + "evidence/", views.GrantView, "get", "post"),
    endpoint(scoped + "evidence/<int:object_id>/", views.GrantView, "delete"),
    endpoint(scoped + "assignments/", views.AssignmentView, "get", "post"),
    endpoint(scoped + "assignments/<int:object_id>/", views.AssignmentView, "patch", "delete"),
    endpoint(scoped + "catalogue-options/", views.OptionsView, "get"),
    endpoint(scoped + "dashboard/", views.AnalyticsView, "get"),
    endpoint(scoped + "analytics/", views.AnalyticsView, "get"),
    path(scoped + "reports/", views.AnalyticsView.as_view(), {"mode": "reports"}),
    endpoint(scoped + "reports/export/", views.ExportView, "post"),
]
for prefix, group in (("teams/", "teams"), ("job-roles/", "job_roles")):
    route = scoped + prefix
    detail = route + "<int:object_id>/"
    urlpatterns += [
        endpoint(route, views.GroupView, "get", "post", group=group),
        endpoint(detail, views.GroupView, "get", "patch", "delete", group=group),
        endpoint(detail + "members/", views.GroupMembersView, "get", "post", group=group),
        endpoint(
            detail + "members/<int:member_id>/", views.GroupMembersView, "delete", group=group
        ),
    ]
