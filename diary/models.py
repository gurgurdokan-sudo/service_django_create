from django.db import models
from django.urls import reverse
from dashboard.models import UseUser

class Entry(models.Model):
    class Mood(models.TextChoices):
        GREAT = 'great', '😄 最高'
        GOOD = 'good', '🙂 良い'
        NORMAL = 'normal', '😐 普通'
        BAD = 'bad', '😞 いまいち'
        TERRIBLE = 'terrible', '😢 最悪'

    office = models.ForeignKey(
        'dashboard.Office', on_delete=models.PROTECT, null=True, blank=True,
        related_name='diary_entries', verbose_name='事務所',
    )
    user = models.ForeignKey(
        UseUser, verbose_name='利用者',
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    title = models.CharField(verbose_name='タイトル', max_length=200)
    body = models.TextField(verbose_name='本文')
    date = models.DateField(verbose_name='日付')
    category = models.CharField(
        verbose_name='種別', default='diary', max_length=20,
        choices=[('event','event'), ('diary','diary')],
    )
    published_at = models.DateTimeField(
        verbose_name='公開日付', null=True, blank=True, db_index=True
    )
    is_public = models.BooleanField(verbose_name="公開Flag", default=False)
    mood = models.CharField(
        verbose_name='気分', max_length=10, choices=Mood, default=Mood.NORMAL
    )
    image = models.ImageField(
        verbose_name='画像', upload_to='diary_images/%Y/%m/', blank=True, null=True
    )
    created_at = models.DateTimeField('作成日時', auto_now_add=True)
    updated_at = models.DateTimeField('更新日時', auto_now=True)
    slack_ts = models.CharField(
        'Slackメッセージts', max_length=32, unique=True,
        blank=True, null=True, editable=False,
        help_text='Slackから取り込んだメッセージの重複防止用ID',
    )

    class Meta:
        ordering = ['-date', '-created_at']
        verbose_name = '日報'
        verbose_name_plural = '日報'

    def __str__(self):
        return f'{self.date} {self.title}'

    def get_absolute_url(self):
        return reverse('diary:detail', kwargs={'pk': self.pk})
