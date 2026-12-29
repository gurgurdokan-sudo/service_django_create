from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import DateField, Exists, OuterRef, Q
from django.db.models.functions import TruncMonth
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import generic
from django.core.management import call_command

from dashboard.models import ServiceMonthlyRecord
from employees.permissions import has_delete_permission
from .forms import EntryForm
from .models import Entry


class OfficeEntryMixin(LoginRequiredMixin):
    # 利用者・日報月・所属事業所が一致する日報だけを取得する。
    @classmethod
    def filter_by_office(cls, qs, user):
        office_id = getattr(user, 'office_id', None)
        if not getattr(user, 'is_active', False) or not office_id:
            return qs.none()
        return qs.filter(office_id=office_id)

    def get_queryset(self):
        qs = super().get_queryset()
        return self.filter_by_office(qs, self.request.user)

class OfficeFormMixin:
    # フォームでも、利用者・日付と事業所の対応を検証する。
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['office_id'] = (
            getattr(self.request.user, 'office_id', None)
            if self.request.user.is_active else None
        )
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

class EntryTogglePublicView(LoginRequiredMixin, generic.View):
    http_method_names = ['post']

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if not has_delete_permission(request.user):
                raise PermissionDenied('公開状態を変更する権限がありません')
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, pk, *args, **kwargs):
        office_id = getattr(request.user, 'office_id', None)
        if not request.user.is_active or not office_id:
            qs = Entry.objects.none()
        else:
            qs = Entry.objects.filter(office_id=office_id)
        entry:Entry
        entry = get_object_or_404(qs, pk=pk)
        entry.is_public = not entry.is_public
        update_fields=['is_public', 'updated_at']

        if entry.is_public:
            entry.published_at = timezone.now()
            update_fields.append('published_at')
            messages.success(request, f'「{entry.title}」を公開しました。')
        else:
            messages.success(request, f'「{entry.title}」を非公開に戻しました。')

        entry.save(update_fields=update_fields)

        next_url = request.POST.get('next')
        if next_url and url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect('diary:list')


class EntryDetailView(OfficeEntryMixin, generic.DetailView):
    model = Entry


class EntryCreateView(LoginRequiredMixin, OfficeFormMixin, generic.CreateView):
    model = Entry
    form_class = EntryForm

    def form_valid(self, form):
        messages.success(self.request, '日報を作成しました。')
        return super().form_valid(form)

    def form_valid(self, form):
        form.instance.office_id = getattr(self.request.user, 'office_id', None)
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

class SyncSlackView(LoginRequiredMixin, generic.View):
    def post(self, request):
        if not has_delete_permission(request.user):
            raise PermissionDenied
        office_id = getattr(request.user, 'office_id', None)
        if not office_id:
            messages.error(request, '所属事業所が設定されていないため取り込めません。')
            return redirect('diary:list')
        from io import StringIO
        out = StringIO()
        try:
            call_command('sync_slack', days=2, draft=True, office_id=office_id, stdout=out)
        except Exception:
            messages.error(request, 'Slackからの取り込みに失敗しました。')
            return redirect('diary:list')
        import re
        m = re.search(r'完了: 新規 (\d+) 件 / スキップ (\d+) 件', out.getvalue())
        if m:
            messages.success(request, f'Slackから取り込みました（新規 {m.group(1)} 件 / スキップ {m.group(2)} 件）。')
        else:
            messages.success(request, 'Slackからの取り込みが完了しました。')
        return redirect('diary:list')
