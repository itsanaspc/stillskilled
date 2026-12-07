from django.urls import path

from .views import (
    CategoryList,
    CustomSkillCreate,
    CustomSkillDetail,
    EvidenceList,
    PortfolioDetail,
    PortfolioList,
    PortfolioStatus,
    SkillList,
)

urlpatterns = [
    path("skill-categories/", CategoryList.as_view(), name="skill-categories"),
    path("skills/", SkillList.as_view(), name="skill-catalogue"),
    path("skills/custom/", CustomSkillCreate.as_view(), name="custom-skill"),
    path("skills/custom/<int:pk>/", CustomSkillDetail.as_view(), name="custom-skill-detail"),
    path("me/skills/", PortfolioList.as_view(), name="portfolio"),
    path("me/skills/<int:pk>/", PortfolioDetail.as_view(), name="portfolio-detail"),
    path(
        "me/skills/<int:pk>/archive/",
        PortfolioStatus.as_view(archived=True),
        name="portfolio-archive",
    ),
    path("me/skills/<int:pk>/restore/", PortfolioStatus.as_view(), name="portfolio-restore"),
    path("me/skills/<int:pk>/evidence/", EvidenceList.as_view(), name="skill-evidence"),
]
