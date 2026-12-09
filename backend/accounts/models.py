import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class AccessCategory(models.TextChoices):
    INDIVIDUAL = "individual", "Individual user"
    ORGANISATION_ADMIN = "organisation_administrator", "Organisation administrator"
    ORGANISATION_MEMBER = "organisation_member", "Organisation member"
    PLATFORM_ADMIN = "platform_administrator", "Platform administrator"


class UserManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        return super().normalize_email(email).strip().lower()

    def get_by_natural_key(self, username):
        return super().get_by_natural_key(self.normalize_email(username))

    def _create_user(self, email, password, **extra_fields):
        email = self.normalize_email(email)
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields["is_staff"] = False
        extra_fields["is_superuser"] = False
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Platform administrators must be staff and superusers.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    verified_email = models.EmailField(max_length=254, blank=True, default="", editable=False)
    first_name = models.CharField(max_length=80, blank=True)
    last_name = models.CharField(max_length=80, blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    company = models.CharField(max_length=120, blank=True)
    bio = models.CharField(max_length=600, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="accounts_user_email_lower_unique"),
        ]

    def clean(self):
        super().clean()
        self.email = self.__class__.objects.normalize_email(self.email)

    def save(self, *args, **kwargs):
        self.email = self.__class__.objects.normalize_email(self.email)
        fields = kwargs.get("update_fields")
        if (
            self.verified_email
            and self.verified_email != self.email
            and (fields is None or "email" in fields)
        ):
            self.verified_email = ""
            if fields is not None:
                kwargs["update_fields"] = {*fields, "verified_email"}
        return super().save(*args, **kwargs)

    @property
    def email_verified(self):
        return bool(self.verified_email and self.email == self.verified_email)

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name or self.email

    def __str__(self):
        return self.email

    @property
    def access_category(self):
        if self.is_staff and self.is_superuser:
            return AccessCategory.PLATFORM_ADMIN
        return AccessCategory.INDIVIDUAL

    @property
    def account_status(self):
        return "active" if self.is_active else "inactive"
