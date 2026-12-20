import os
import boto3
import tempfile
from botocore.exceptions import ClientError

from urllib.parse import quote
from django.http import HttpResponse
from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone

from dashboard.context_processors import get_office
from dashboard.excel.excel_utils import convert_xlsx_to_pdf
from dashboard.models import UseUser
from dashboard.excel.excel_writer import get_service_sheet_path, create_service_sheet
from dashboard.excel.claim_excel_writer import create_claim_invoice_excel, get_claim_invoice_path
from dashboard.services.summary import build_service_summary
from dashboard.views.user_service_view import build_user_service_context

import logging
logger = logging.getLogger(__name__)

def download_service_sheet(request, user_id):
    """
        Excelファイルをダウンロードするビュー関数。ユーザーIDと年月を指定して、既に作成済みのサービス提供表を返す。
        ローカル環境ではファイルシステムから、S3環境ではS3バケットからファイルを取得する。
    """    
    user = get_object_or_404(UseUser, id=user_id)
    year = int(request.GET.get('dis_year',2000))
    month = int(request.GET.get('dis_month',1))
# ローカルの場合
    if settings.DJANGO_ENV == 'dev':
        file_path, filename = get_service_sheet_path(user, year, month)
        if not os.path.exists(file_path):
            messages.error(request, 'ファイルが作成されていません')
            return redirect('dashboard:user_list')
        with open(file_path, 'rb') as f:
            response = HttpResponse(
                f.read(),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            logger.info(f'{filename}を出力')
            response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(filename)}"
            return response

# s3の場合
    else:
        key, filename = get_service_sheet_path(user, year, month)
        s3 = boto3.client('s3')
        obj = s3.get_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)
        file_bytes = obj['Body'].read()
        response = HttpResponse(
            file_bytes,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(filename)}"
        return response

def download_claim_invoice_pdf(request, user_id):
    office = get_office(request)
    # 実際のUseUserとOfficeの紐付けフィールドで必ず権限を確認する
    user = get_object_or_404(UseUser, id=user_id)

    year_value = request.GET.get("year") or request.GET.get("dis_year")
    month_value = request.GET.get("month") or request.GET.get("dis_month")
    if not year_value or not month_value:
        return HttpResponse("年月が指定されていません", status=400)
    try:
        year = int(year_value)
        month = int(month_value)
    except (TypeError, ValueError):
        return HttpResponse("年月の指定が不正です", status=400)
    xlsx_path, filename = get_claim_invoice_path(user, year, month)

    temp_path = None
    try:
        local_xlsx_path = xlsx_path
        if not os.path.exists(xlsx_path):
            if not settings.AWS_STORAGE_BUCKET_NAME:
                return HttpResponse("請求書ファイルが見つかりません", status=404)
            with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
                temp_path = tmp.name
            try:
                s3 = boto3.client("s3", region_name=getattr(settings, "AWS_REGION", None))
                s3.download_file(settings.AWS_STORAGE_BUCKET_NAME, xlsx_path, temp_path)
            except ClientError as e:
                if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NoSuchBucket"):
                    return HttpResponse("請求書ファイルが見つかりません", status=404)
                raise
            local_xlsx_path = temp_path
        pdf_bytes = convert_xlsx_to_pdf(local_xlsx_path)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = (
        f"attachment; filename*=UTF-8''{quote(filename.replace('.xlsx', '.pdf'))}"
    )
    return response
def export_excel(request,user_id):
    now = timezone.now()
    year = int(request.GET.get('year', now.year))
    month = int(request.GET.get('month', now.month))
    logger.info(f'{year}-{month}をExcel出力')
    context = build_user_service_context(office=get_office(request),user_id=user_id,year=year,month=month)
    try:
        create_service_sheet(context)
        summary = build_service_summary(
            context["user"], year, month, save=False
        )
        create_claim_invoice_excel(
            summary=summary,
            profile=context["claim_invoice_profile"],
            user=context["user"],
            year=year,
            month=month,
        )
    except PermissionError as pe:
        logger.warning(f"Excel出力時のパーミッションエラー (ファイルが開かれています): {pe}")
        return redirect('dashboard:user_list')
    messages.success(request,f'{context["user"].name} 様のExcelを作成しました')
    return redirect('dashboard:user_list')