from django.db import models


class OfficeUser(models.Model):
    office = models.ForeignKey('Office', on_delete=models.PROTECT, related_name='office_users', verbose_name='事業所')
    user = models.ForeignKey('UseUser', on_delete=models.CASCADE, related_name='office_users', verbose_name='利用者')
    is_archived = models.BooleanField(default=False, verbose_name='事業所内でアーカイブ')
    started_on = models.DateField(null=True, blank=True, verbose_name='利用開始日')
    ended_on = models.DateField(null=True, blank=True, verbose_name='利用終了日')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '事業所-利用者'
        verbose_name_plural = '事業所-利用者'
        constraints = [models.UniqueConstraint(fields=['office', 'user'], name='unique_office_user')]

    def __str__(self):
        return f'{self.office} - {self.user}'
