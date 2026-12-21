import re
from calendar import monthrange
from datetime import date

from django.db import models
from django.utils import timezone
from dashboard.models.const import CARE_LEVEL_LIMIT_UNITS

class UseUser(models.Model):
    """被保険者の情報を管理するモデル"""

    class Meta:
        verbose_name_plural = "利用者"

    care_manager = models.ForeignKey(
        'CareManager',
        on_delete=models.SET_NULL,
        null=True,
        related_name="users",
        verbose_name='ケアマネージャー'
    )
    name = models.CharField(max_length=100, verbose_name='被保険者氏名')
    name_kana = models.CharField(max_length=100, verbose_name='フリガナ')
    insured_number = models.CharField(unique=True, max_length=10, verbose_name='被保険者番号')
    date_of_birth = models.DateField(verbose_name='生年月日')
    GENDER_CHOICES = [('male', '男性'), ('female', '女性'), ]
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, verbose_name='性別')

    # 請求書利用フィールド
    phone = models.CharField(verbose_name='電話番号', max_length=20, null=True, blank=True)
    postal_code = models.CharField(verbose_name='郵便番号', max_length=20, null=True, blank=True)
    address = models.CharField(verbose_name='住所', max_length=100, null=True, blank=True)

    notes = models.TextField(verbose_name='メモ', blank=True, default="")
    is_archived = models.BooleanField(verbose_name='アーカイブ済み', default=False)

    def __str__(self):
        return self.name

    def get_public_assistance(self, year, month):
        """ 指定した日付時点で有効な生保データを1件返す """
        target_date = date(year, month, 1)
        return self.public_assistance.filter(
            is_active=True,
            start_date__lte=target_date,
            end_date__gte=target_date
        ).first()

    def get_monthly_record(self, year, month):
        """指定した日付時点で有効な生保データを1件返す"""
        return self.monthly_records.filter(
            date=date(year, month, 1),
        )

    @property
    def display_postal_code(self):
        digits = re.sub(r"\D", "", self.postal_code or "")

        if not digits:
            return ""
        if len(digits) == 7:
            return f"〒{digits[:3]}-{digits[3:]}"
        return f"〒{self.postal_code.strip()}"

    @property
    def birth_date_value(self) -> str:
        return (
            self.date_of_birth.strftime("%Y%m%d")
            if self.date_of_birth
            else ""
        )

    @property
    def gender_disp(self) -> str:
        return '1' if self.gender == 'male' else '2'

    @property
    def is_public_assistance_for_month(self):
        """ 前月で生保だったか判定する """
        return self.public_assistance.filter(is_active=True).exists()

    @property
    def current_certificate(self):
        """今日時点での認定情報を返す"""
        today = timezone.now().date()
        return self.certificates.filter(
            limit_start__lte=today,
            limit_end__gte=today
        ).first()

    def get_certificate_for_month(self, year, month):
        """サービス提供月に有効な認定情報を返す"""
        target_date = date(year, month, 1)
        return self.certificates.filter(
            limit_start__lte=target_date,
            limit_end__gte=target_date
        ).first()

    @property
    def max_separate_payment(self) -> int | None:
        """要介護度に応じた区分支給限度基準額（単位）を返す"""
        return CARE_LEVEL_LIMIT_UNITS.get(self.care_level)

    @property
    def care_level(self):  # certificateとlimit_endは存在する前提
        """現時点で有効な要介護 画面アラート用"""
        cert = self.current_certificate
        return cert.care_level if cert else '認定情報更新が必要'

    def get_certificate(self, year, month):
        """ 指定した日付時点で有効な認定データを1件返す """
        year = int(year)
        month = int(month)
        month_start = date(year, month, 1)
        month_end = date(year, month, monthrange(year, month)[1])

        return (
            self.certificates.filter(
                limit_start__lte=month_end,
                limit_end__gte=month_start,
            )
            .order_by("-is_active", "-limit_start")
            .first()
        )

    def latest_changed_cert(self, year, month):  # 紐づく介護認定情報
        return self.certificates.filter(
            limit_start__year=year,
            limit_start__month=month,
            is_active=True
        ).first()  # 前提1件