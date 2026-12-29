import re
from decimal import Decimal, ROUND_HALF_UP

from datetime import date
from decimal import Decimal
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from .const import LEVEL_CHOICES, STAY_TIME_CHOICES, SERVICE_TYPE_CHOICES, UNIT_PRICE_TABLE, SERVICE_TYPE_CODE


class ServiceMaster(models.Model):
    """提供されるサービスのマスターデータを管理するモデル"""
    class Meta:
        verbose_name_plural = "利用サービス マスタ"

    care_level = models.CharField(
        max_length=10,
        choices=LEVEL_CHOICES,
        verbose_name='要介護状態区分'
    )
    stay_time_category = models.CharField(
        max_length=20,
        choices=STAY_TIME_CHOICES,
        verbose_name='滞在時間区分'
    )
    service_code = models.CharField(
        max_length=20,
        verbose_name='サービスコード'
    )
    service_name = models.CharField(
        max_length=20,
        verbose_name='サービス名'
    )
    unit = models.IntegerField(verbose_name='単位')  # 409 など
    description = models.CharField(
        max_length=100,
        default="2026-03-01",
        verbose_name='サービス説明'
    )
    service_type_code = models.IntegerField(
        choices=SERVICE_TYPE_CHOICES,
        default=SERVICE_TYPE_CODE,
        verbose_name='種類コード',
        help_text="""地域密着型通所介護 → 78
                    通所介護（通常規模） → 79
                    通所介護（大規模Ⅰ） → 80
                    通所介護（大規模Ⅱ） → 81"""
    )  # 種類コード: 78 （地域密着型通所介護）

    valid_from = models.DateField(null=True, blank=True, verbose_name='適用開始日')

    @classmethod
    def for_month(cls, care_level, stay_time_category, service_type_code, year, month):
        first = date(year, month, 1)
        return (
            cls.objects.filter(care_level=care_level, stay_time_category=stay_time_category, service_type_code=service_type_code)
            .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=first))
            .order_by(F('valid_from').desc(nulls_last=True), '-id')
            .first()
        )

    def __str__(self):
        return str(self.service_name)


class AddOnServiceQuerySet(models.QuerySet):
    def delete(self):
        for obj in list(self):
            obj._check_delete_references()
        return super().delete()


class AddOnService(models.Model):
    class Meta:
        verbose_name_plural = "加算マスタ"

    service_type_code = models.IntegerField(
        choices=SERVICE_TYPE_CHOICES,
        default=SERVICE_TYPE_CODE,
        verbose_name='種類コード',
        help_text="""地域密着型通所介護 → 78
                    通所介護（通常規模） → 79
                    通所介護（大規模Ⅰ） → 80
                    通所介護（大規模Ⅱ） → 81"""
    )  # 種類コード: 78 （地域密着型通所介護）
    service_code = models.CharField(max_length=20)
    type = models.CharField(choices=[("unit", "単位"), ("rate", "率")])
    unit = models.IntegerField(null=True, blank=True)
    rate = models.DecimalField(max_digits=5, decimal_places=3, null=True, blank=True)
    service_name = models.CharField(max_length=100)
    price = models.IntegerField(null=True, blank=True)  # 単価（1000円 など）
    category = models.CharField(max_length=20)
    is_tax = models.BooleanField(default=False, verbose_name='課税')  # 非課税 / 課税
    insurance_type = models.CharField(max_length=20, verbose_name='保険適用', choices=[
        ("insurance", "保険内"),
        ("self_pay", "自費")
    ])
    apply_unit = models.CharField(max_length=20, verbose_name='適用種類', choices=[
        ("monthly", "月ごと"),
        ("per_day", "日ごと"),
        ("per_service", "サービスごと")
    ], null=True, blank=True)
    medical_deduction = models.BooleanField(default=False, null=True, blank=True, verbose_name='医療費控除対象')  # 医療費控除対象

    @property
    def rate100(self):
        if self.rate is not None:
            return (self.rate * 100).normalize()
        return None

    @property
    def unit_or_price(self):
        if self.unit is not None:
            return f'{self.unit} 単位'
        if self.price is not None:
            return f'{self.price} 円'
        if self.rate is not None:
            return f"{self.rate100.normalize():f}%"
        return "-"

    def full_code(self) -> str:
        return f'{self.service_type_code}{self.service_code}'

    def get_unit(self, service_units):
        if service_units <= 0 or self.rate is None:
            return 0
        value = Decimal(service_units) * Decimal(str(self.rate))
        return int(value.quantize(Decimal('1'), rounding=ROUND_HALF_UP))

    valid_from = models.DateField(null=True, blank=True, verbose_name='適用開始日')
    objects = AddOnServiceQuerySet.as_manager()

    def version_for_month(self, year, month):
        first = date(year, month, 1)
        qs = type(self).objects.filter(service_type_code=self.service_type_code)
        if self.service_code in ('0', '', None):
            qs = qs.filter(service_code=self.service_code, service_name=self.service_name)
        else:
            qs = qs.filter(service_code=self.service_code)
        return qs.filter(Q(valid_from__isnull=True) | Q(valid_from__lte=first)).order_by(F('valid_from').desc(nulls_last=True), '-id').first() or self

    def snapshot(self):
        return {'id': self.id, 'service_name': self.service_name, 'service_code': self.service_code, 'service_type_code': self.service_type_code, 'type': self.type, 'unit': self.unit, 'rate': str(self.rate) if self.rate is not None else None, 'price': self.price, 'category': self.category, 'is_tax': self.is_tax, 'insurance_type': self.insurance_type, 'apply_unit': self.apply_unit, 'medical_deduction': self.medical_deduction}

    @classmethod
    def from_snapshot(cls, data):
        data = dict(data or {})
        rate = data.get('rate')
        return cls(id=data.get('id'), service_name=data.get('service_name') or '', service_code=data.get('service_code'), service_type_code=data.get('service_type_code'), type=data.get('type') or 'fixed', unit=data.get('unit'), rate=Decimal(str(rate)) if rate not in (None, '') else None, price=data.get('price'), category=data.get('category') or 'other', is_tax=bool(data.get('is_tax')), insurance_type=data.get('insurance_type') or 'care', apply_unit=data.get('apply_unit') or 'daily', medical_deduction=bool(data.get('medical_deduction')))

    def _check_delete_references(self):
        if self.pk is None:
            return
        if OfficeAddOnSetting.objects.filter(addon_id=self.pk).exists():
            raise ValidationError('事業所の加算設定で参照されているため削除できません')
        if Office.objects.filter(default_service_id=self.pk).exists():
            raise ValidationError('事業所のデフォルト加算で参照されているため削除できません')
        ServicePlan = apps.get_model('dashboard', 'ServicePlan')
        for actual in ServicePlan.objects.exclude(actual_json__isnull=True).values_list('actual_json', flat=True):
            if not isinstance(actual, dict):
                continue
            for day_info in actual.values():
                addon = day_info.get('addon') if isinstance(day_info, dict) else None
                if isinstance(addon, dict) and (str(self.pk) in addon or any(isinstance(v, dict) and v.get('id') == self.pk for v in addon.values())):
                    raise ValidationError('実績データで参照されているため削除できません')
        Record = apps.get_model('dashboard', 'ServiceMonthlyRecord')
        for pattern in Record.objects.exclude(addon_pattern__isnull=True).values_list('addon_pattern', flat=True):
            if isinstance(pattern, dict):
                ids = list(pattern.keys()) + [v.get('id') for v in pattern.values() if isinstance(v, dict)]
            elif isinstance(pattern, (list, tuple)):
                ids = list(pattern)
            else:
                ids = [pattern]
            if str(self.pk) in [str(i) for i in ids]:
                raise ValidationError('加算パターンで参照されているため削除できません')

    def delete(self, *args, **kwargs):
        self._check_delete_references()
        return super().delete(*args, **kwargs)

    def __str__(self):
        return self.service_name + ' (' + self.type + ')'


class Municipality(models.Model):
    class Meta:
        verbose_name_plural = "保険者（地域）マスタ"

    municipality_code = models.CharField(max_length=6, unique=True, verbose_name='保険者番号')  # 112300
    prefecture = models.CharField(max_length=50, blank=True, null=True, verbose_name='都道府県')
    name = models.CharField(max_length=50, verbose_name='市区町村')  # 新座市
    area_grade = models.IntegerField(choices=[(i, f"{i}地域") for i in range(1, 8)], verbose_name='地域区分')

    def __str__(self):
        return f"{self.name}（{self.municipality_code}）"


class Office(models.Model):
    class Meta:
        verbose_name_plural = "事務所マスタ"

    addons = models.ManyToManyField(
        "AddOnService",
        through="OfficeAddOnSetting",
        related_name="offices",
        blank=True,
    )
    name = models.CharField(max_length=100)
    office_number = models.IntegerField()
    municipality = models.ForeignKey('Municipality', verbose_name='保険者（地域）', on_delete=models.PROTECT)
    default_service = models.ForeignKey('AddOnService', on_delete=models.PROTECT, null=True, blank=True)
    service_type_code = models.IntegerField(
        choices=SERVICE_TYPE_CHOICES,
        default=SERVICE_TYPE_CODE,
        verbose_name='種類コード',
        help_text="""地域密着型通所介護 → 78
                    通所介護（通常規模） → 79
                    通所介護（大規模Ⅰ） → 80
                    通所介護（大規模Ⅱ） → 81"""
    )  # 種類コード: 78 （地域密着型通所介護）

    # 請求書利用フィールド
    _phone = models.CharField(verbose_name='電話番号', max_length=20, null=True, blank=True)
    _postal_code = models.CharField(verbose_name='郵便番号', max_length=20, null=True, blank=True)
    _address = models.CharField(verbose_name='住所', max_length=100, null=True, blank=True)
    _bank_account = models.CharField(verbose_name='口座情報', max_length=100, null=True, blank=True)

    # Slack連携設定（事業所ごとにボットを持てるようにする。値は管理サイトから設定）
    _slack_bot_token = models.CharField(
        'Slack Botトークン', max_length=100, blank=True, default='',
        help_text='xoxb- で始まるトークン。出退勤ボタン・日報プロンプトの送信に使用',
    )
    _slack_app_token = models.CharField(
        'Slack Appトークン', max_length=100, blank=True, default='',
        help_text='xapp- で始まるトークン（Socket Mode接続用）',
    )
    _slack_channel = models.CharField(
        'Slack チャンネル', max_length=100, blank=True, default='',
        help_text='通知用のチャンネルID'
    )

    @property
    def slack_bot_token(self):
        return self._slack_bot_token

    @property
    def channel(self):
        return self._slack_channel or None

    @property
    def display_postal_code(self):
        digits = re.sub(r"\D", "", self._postal_code or "")

        if not digits:
            return ""
        if len(digits) == 7:
            return f"〒{digits[:3]}-{digits[3:]}"
        return f"〒{self.postal_code.strip()}"

    @property
    def simple_name(self):
        try:
            return self.name.split()[:2]
        except IndexError:
            raise IndexError('事務所名がスペース区切りできない')

    @property  # 地域区分ごとの単位単価テーブル
    def unit_price(self):
        return UNIT_PRICE_TABLE.get(self.municipality.area_grade, 1)

    @property
    def pref_code(self) -> int:  # 都道府県コードを事務所番号から切り出し
        return int(str(self.office_number)[:2])

    def default_service_for(self, year, month):
        if not self.default_service_id:
            return None
        return self.default_service.version_for_month(year, month)

    def __str__(self):
        return self.name


class OfficeAddOnSetting(models.Model):
    office = models.ForeignKey(
        'Office',
        on_delete=models.CASCADE,
        related_name="addon_settings",
    )
    addon = models.ForeignKey(
        'AddOnService',
        on_delete=models.PROTECT,
        related_name="office_settings",
    )
    is_enabled = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)
    price_override = models.IntegerField(null=True, blank=True, verbose_name='価格上書き')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["office", "addon"],
                name="unique_office_addon_setting",
            ),
        ]

    def __str__(self):
        return (
            f"{self.addon.service_name} "
            f"モーダル表示={self.is_enabled} "
            f"事業所表示={self.is_archived}"
        )