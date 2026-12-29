from django.contrib import messages
from django.shortcuts import redirect

def csrf_failure(request, reason=''):
    messages.warning(request, 'セッションの有効期限が切れました。もう一度ログインしてください。')
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    url = '/login/'
    if next_url.startswith('/'):
        from urllib.parse import quote
        url += '?next=' + quote(next_url)
    return redirect(url)

def handler403(request, exception=None):
    from django.shortcuts import render
    return render(request, '404.html', status=403)
