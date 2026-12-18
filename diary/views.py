from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import DateField, Exists, OuterRef, Q
from django.db.models.functions import TruncMonth
from django.http import FileResponse, Http404
from django.urls import reverse_lazy
from django.utils.cache import patch_cache_control
from django.views import generic

from dashboard.models import ServiceMonthlyRecord
from .forms import EntryForm
from .models import Entry


class OfficeEntryMixin(LoginRequiredMixin):
    # 利用者・日報月・所属事業所が一致する日報だけを取得する。
    # 月間提供表を日報の所属判定に使う暫定案。運用確認とテストが必要。
    def get_queryset(self):
        qs = super().get_queryset()
        office_id = getattr(self.request.user, 'office_id', None)
        if not self.request.user.is_active or not office_id:
            return qs.none()
        qs = qs.annotate(
            entry_month=TruncMonth('date', output_field=DateField())
        )
        matching_month = ServiceMonthlyRecord.objects.filter(
            user_id=OuterRef('user_id'),
            office_id=office_id,
            date=OuterRef('entry_month'),
        )
        return qs.filter(Exists(matching_month))


class OfficeFormMixin:
    # フォームでも、利用者・日付と事業所の対応を検証する。
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['office_id'] = (getattr(self.request.user, 'office_id', None)
                               if self.request.user.is_active else None)
        return kwargs


class EntryListView(OfficeEntryMixin, generic.ListView):
    model = Entry
    paginate_by = 10

    def get_queryset(self):
        queryset = super().get_queryset()
        keyword = self.request.GET.get('q', '').strip()
        if keyword:
            queryset = queryset.filter(Q(title__icontains=keyword) | Q(body__icontains=keyword))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['keyword'] = self.request.GET.get('q', '')
        return context


class EntryDetailView(OfficeEntryMixin, generic.DetailView):
    model = Entry


class EntryCreateView(LoginRequiredMixin, OfficeFormMixin, generic.CreateView):
    model = Entry
    form_class = EntryForm

    def form_valid(self, form):
        messages.success(self.request, '日報を作成しました。')
        return super().form_valid(form)


class EntryUpdateView(OfficeEntryMixin, OfficeFormMixin, generic.UpdateView):
    model = Entry
    form_class = EntryForm

    def form_valid(self, form):
        messages.success(self.request, '日報を更新しました。')
        return super().form_valid(form)


class EntryDeleteView(OfficeEntryMixin, generic.DeleteView):
    model = Entry
    success_url = reverse_lazy('diary:list')

    def dispatch(self, request, *args, **kwargs):
        # 未ログイン時の処理をLoginRequiredMixinに任せる。
        if request.user.is_authenticated:
            from employees.permissions import has_delete_permission
            if not has_delete_permission(request.user):
                from django.core.exceptions import PermissionDenied
                raise PermissionDenied('削除権限がありません')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, '日報を削除しました。')
        return super().form_valid(form)


class EntryImageView(OfficeEntryMixin, generic.DetailView):
    # 日報と同じ権限を確認してから画像を返す。
    model = Entry

    def get(self, request, *args, **kwargs):
        entry = self.get_object()
        if not entry.image:
            raise Http404('画像がありません')
        # 画像として扱う形式を限定し、HTML等を画像扱いしない。
        extension = entry.image.name.rsplit('.', 1)[-1].lower()
        types = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png',
                 'gif': 'image/gif', 'webp': 'image/webp'}
        if extension not in types:
            raise Http404('表示できない画像形式です')
        try:
            image_file = entry.image.open('rb')
        except (FileNotFoundError, OSError):
            raise Http404('画像がありません')
        response = FileResponse(image_file, content_type=types[extension])
        response['X-Content-Type-Options'] = 'nosniff'
        patch_cache_control(response, private=True, no_store=True)
        return response