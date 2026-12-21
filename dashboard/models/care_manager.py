from django.conf import settings
from django.db import models, transaction


class CareManager(models.Model):
    class Meta:
        verbose_name_plural = "ケアマネジャー"

    name = models.CharField(
                            max_length=100,
                            verbose_name='担当者名'
                        )

    care_manager_number = models.CharField(
                            max_length=13,
                            verbose_name="居宅介護支援専門員番号",
                            blank=True,
                            null=True
                        )

    staff = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="care_manager",
        verbose_name="スタッフ",
    )
    office_name = models.CharField(
                            max_length=200,
                            verbose_name='居宅介護支援事業所名'
                        )

    care_management_office_number = models.CharField(
                            max_length=10,
                            verbose_name="居宅介護支援事業所番号"
                        )

    tel = models.CharField(
                            max_length=20,
                            blank=True,
                            null=True
                        )

    fax = models.CharField(
                            max_length=20,
                            blank=True,
                            null=True
                        )

    def __str__(self):
        return f"{self.name}（{self.office_name}）"

    def save(self, *args, **kwargs):
        if self._state.adding and self.staff_id is None:
            with transaction.atomic():
                self.staff = self._create_staff()
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    def _create_staff(self):
        from django.contrib.auth import get_user_model

        parts = (self.name or "").replace("　", " ").split()
        last_name = parts[0] if parts else ""
        first_name = " ".join(parts[1:]) if len(parts) > 1 else ""
        user_model = get_user_model()
        username = self._unique_username(user_model, last_name, first_name)
        # password=None はログイン不可（既存Staff作成でパスワード未入力時と同じ）
        return user_model.objects.create_user(
            username=username,
            password=None,
            last_name=last_name,
            first_name=first_name,
        )

    @staticmethod
    def _unique_username(user_model, last_name, first_name):
        # 既存の従業員作成（employees/views.py）と同じ方式で生成する
        import re

        try:
            import pykakasi

            kakasi = pykakasi.kakasi()
            result = kakasi.convert(f"{last_name} {first_name}".strip())
            base = "".join(item["hepburn"] for item in result)
        except Exception:
            base = ""
        base = re.sub(r"[^a-zA-Z0-9]", "", base).lower() or "caremanager"
        base = base[:140]
        username = base
        counter = 1
        while user_model.objects.filter(username=username).exists():
            counter += 1
            username = f"{base}{counter}"
        return username

    def delete(self, *args, **kwargs):
        staff_id = self.staff_id
        with transaction.atomic():
            result = super().delete(*args, **kwargs)
            if staff_id:
                from django.contrib.auth import get_user_model

                get_user_model().objects.filter(pk=staff_id).delete()
        return result
