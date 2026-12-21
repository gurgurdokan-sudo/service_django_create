from django import forms

from dashboard.models import ServiceMonthlyRecord, UseUser
from .models import Entry


class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ['date', 'title', 'user', 'mood', 'image', 'body']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'title': forms.TextInput(attrs={'placeholder': '利用者の様子'}),
            'body': forms.Textarea(attrs={'rows': 10, 'placeholder': '今日の利用者の詳細'}),
            'user': forms.Select(attrs={'class': 'form-control'}),
            'image': forms.FileInput(),
        }

    def __init__(self, *args, office_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.office_id = office_id
        # 所属がなければ利用者候補を表示しない。
        self.fields['user'].queryset = (
            UseUser.objects.filter(is_archived=False, monthly_records__office_id=office_id).distinct()
            if office_id else UseUser.objects.none()
        )
        self.fields['user'].required = True
        self.fields['user'].empty_label = '選択してください'

    def clean(self):
        cleaned = super().clean()
        user = cleaned.get('user')
        report_date = cleaned.get('date')
        # 選択した利用者・日付の月間提供表が自事業所にあるか確認する。
        if user and report_date:
            month_start = report_date.replace(day=1)
            if not self.office_id or not ServiceMonthlyRecord.objects.filter(
                office_id=self.office_id, user=user, date=month_start
            ).exists():
                raise forms.ValidationError('この事業所・日付の利用者として登録されていません。')
        return cleaned