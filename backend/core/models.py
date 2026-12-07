from django.db import models


class AuthAttemptWindow(models.Model):
    key = models.CharField(primary_key=True, max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Authentication window until {self.expires_at}"
